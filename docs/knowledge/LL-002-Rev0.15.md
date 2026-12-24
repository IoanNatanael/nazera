# NAZERA — Lessons Learned from NEXUS
## LL-002 — Operational Lessons

Revizia 0.8 | 14 decembrie 2026 | Actualizare documentară M-090 aprobată; stare M-091 reconciliată; validarea migrării rămâne la Project Control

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

### LL-002-R — Decision Freshness & Blocker Reconciliation (ID provizoriu)

**Lecție transmisă de operator:** o decizie corectă la momentul emiterii poate deveni depășită atunci când condițiile reale se schimbă. Rezolvarea cauzei unui blocaj nu înseamnă automat recuperarea activității.

**Relație cu LL-001:** B, C, D, F, K; P3, P4, P5, P6, P11, P13. Extindere operațională a principiilor existente, nu principiu fundamental nou.

O decizie de blocare trebuie interpretată în raport cu condițiile și dovezile care au justificat-o. Schimbarea relevantă a acestor condiții impune reevaluarea deciziei, fără a presupune că blocarea anterioară a fost eronată. Distinge conceptual:

| Situație | Semnificație |
|---|---|
| Blocaj activ | Condiția de blocare este încă prezentă. |
| Cauza blocajului eliminată | Există dovezi că acea condiție nu mai este prezentă; alte impedimente pot rămâne. |
| Decizie care necesită reevaluare | Justificarea anterioară trebuie reconciliată cu realitatea actuală. |
| Reluare autorizată | Condițiile actuale, permisiunile și eventualele aprobări necesare permit continuarea. |

**Recomandare preventivă:** reutilizează dovezile, condițiile de ieșire și mecanismele de reconciliere existente. Reevaluează decizia la o schimbare relevantă confirmată sau la punctul normal de recuperare, proporțional cu riscul; nu relua automat acțiuni doar pentru că un blocaj a dispărut. Dacă informația este incompletă ori aprobarea necesară lipsește, păstrează incertitudinea și calea legitimă de escaladare. Conservă progresul, evită execuția duplicată și verifică efectul reluării. O reluare autorizată nu demonstrează singură reluarea reușită.

**Exemplu conceptual (nu incident confirmat):** un serviciu indisponibil determină oprirea unei misiuni. Serviciul revine, dar decizia veche continuă să blocheze misiunea. Sistemul trebuie să verifice starea actuală, celelalte precondiții și autorizația, apoi să permită reluarea legitimă dacă sunt îndeplinite.

**Validare propusă:** pe un scenariu autorizat, confirmă separat menținerea blocării când cauza persistă, reevaluarea când cauza dispare, menținerea blocării dacă există alt impediment sau lipsește o aprobare, precum și reluarea verificată fără duplicare când condițiile permit. Măsoară durata blocării reziduale după eliminarea cauzei și intervențiile umane necesare. Nu impune un motor nou, stări persistente suplimentare sau termene arbitrare de expirare a deciziilor.

**Proveniență și statut:** mesajul operatorului din 12 decembrie 2026. Nu au fost furnizate loguri sau un dosar de incident individual; lecția este consemnată, nu o constatare de defect NAZERA ori o corecție validată.

### LL-002-S — Configured Authority vs. Effective Capability (ID provizoriu)

**Lecție transmisă de operator:** un agent poate avea permisiunea declarată de a executa o operațiune, fără să aibă capacitatea efectivă de a o realiza. NAZERA trebuie să distingă între autoritate, disponibilitatea instrumentelor, accesul efectiv și capacitatea intelectuală. Este posibil ca unele probleme atribuite inteligenței modelului să necesite, în realitate, configurarea corectă a mediului de execuție.

**Relație cu LL-001:** A, E, G, K; P2, P5, P7, P9, P10, P13. Legături cu LL-002-M (comportament real al integrărilor), O/P (evaluare comparativă și resurse), Q (folosirea selectivă a AI) și R (reevaluarea blocajelor). Nu se propune un principiu fundamental suplimentar.

| Dimensiune | Întrebarea distinctă |
|---|---|
| Autoritate declarată | Este operațiunea permisă în mandat și în politica aplicabilă? |
| Disponibilitatea instrumentelor | Există instrumentul necesar și este disponibil în sesiunea de execuție? |
| Acces efectiv | Poate instrumentul accesa resursa autorizată în mediul curent, cu identitatea, configurația și limitele existente? |
| Capacitate intelectuală | Poate modelul înțelege sarcina, selecta și utiliza corect informațiile și instrumentele disponibile? |
| Rezultat operațional | A fost obținut și verificat efectul legitim solicitat? |

Primele patru dimensiuni nu sunt echivalente; nici îndeplinirea lor nu constituie singură dovada rezultatului. Un instrument disponibil nu conferă autoritate. O permisiune declarată nu garantează accesul efectiv, iar lipsa accesului nu demonstrează o incapacitate intelectuală. Un acces necunoscut trebuie consemnat ca necunoscut, nu presupus permis sau refuzat. Dacă autoritatea lipsește ori este neclară, nu se execută operațiunea; se păstrează limitele și se folosește calea aprobată de clarificare sau escaladare.

**Recomandare preventivă:** înainte de a atribui unui model un eșec operațional și de a decide înlocuirea sa cu unul mai performant, distinge cauzele de mandat, instrument, mediu, acces, instrucțiuni și raționament, folosind dovezile deja disponibile și, numai dacă este permis, verificări minime în mediul de test aprobat. Remediază configurația numai în limitele aprobate. Nu trata o restricție legitimă drept defect și nu extinde drepturile pentru a obține un rezultat. Preferă diagnosticarea simplă prin mecanismele existente; nu este necesar implicit un nou motor de calificare a capabilităților.

**Exemplu conceptual (nu incident confirmat):** un agent autorizat să citească un document nu primește instrumentul de citire în sesiunea sa. Un model superior nu poate suplini automat instrumentul lipsă. Verificarea disponibilității și a accesului autorizat precedă atribuirea eșecului raționamentului.

**Validare propusă:** pe o sarcină benignă și autorizată, compară separat același model în configurațiile aprobate relevante și modele diferite în același mediu disponibil. Păstrează sarcina, mandatul, datele, instrumentele, limitele și criteriile de rezultat comparabile; consemnează diferențele inevitabile. Distinge indisponibilitatea, refuzul legitim, eroarea de configurație, eșecul de utilizare și rezultatul neverificat. Nu executa operațiuni neautorizate pentru a testa accesul. Raportează succesul verificat, intervențiile operatorului, apelurile/tokenii și costul per rezultat; nu inventa economii ori cauze.

**Proveniență și statut:** mesajul operatorului din 12 decembrie 2026. Posibila atribuire greșită a unor defecte de mediu modelelor AI este o ipoteză operațională, nu o cauză confirmată pentru un incident NEXUS sau NAZERA. Nu au fost furnizate loguri sau probe comparative; nu se deschide un incident și nu se declară o corecție.

### LL-002-T — Model vs. Agent Runtime (ID provizoriu)

**Lecție transmisă de operator:** performanța unui agent depinde atât de model, cât și de infrastructura sa de execuție.

**Relație cu LL-001:** A, E, G, J, secțiunea 5; P1, P5, P7, P10. Completează LL-002-S: aceasta distinge condițiile capacității efective; T precizează unitatea de evaluare a performanței.

Nu confunda performanța modelului izolat cu cea a ansamblului model–runtime. Contextul disponibil, instrumentele autorizate, calitatea integrării, limitele de execuție și recuperarea pot influența rezultatul. Un eșec al agentului nu dovedește singur o limită intelectuală a modelului; nici un succes al agentului nu permite atribuirea întregului merit modelului.

**Validare propusă:** pe sarcini benigne comparabile, evaluează același model în medii aprobate diferite și modele diferite în același mediu, atunci când este fezabil. Documentează configurația, limitele, diferențele inevitabile, calitatea rezultatului și consumul. Reutilizează calificările LL-002-S/O/P, fără un benchmark paralel obligatoriu.

### LL-002-U — Execution Budget (ID provizoriu)

**Lecție transmisă de operator:** o limită prea mică de pași poate împiedica finalizarea unei sarcini legitime.

**Relație cu LL-001:** B, E, K, secțiunea 5; P3, P7, P9, P11, P13. Legături cu LL-002-P, R, S și T.

Bugetele de execuție trebuie să fie proporționale cu sarcina și riscul. Epuizarea bugetului nu demonstrează singură incapacitatea modelului; consemnează limita atinsă, progresul verificat și ce rămâne de făcut. Preferă împărțirea legitimă a sarcinii în etape și conservarea progresului în cadrul bugetului total aprobat. O ajustare a bugetului necesită autoritatea corespunzătoare. Nu presupune că orice sarcină merită mai mulți pași și nu permite bucle nelimitate, resetarea artificială a contoarelor, depășirea cotelor sau ocolirea restricțiilor.

**Validare propusă:** compară bugete aprobate pe aceeași sarcină, cu limite totale explicite. Raportează rata de finalizare verificată, opririle din cauza bugetului, progresul util, costul și intervenția operatorului. Alege limita suficientă justificată de rezultate, nu maximul disponibil.

### LL-002-V — Adaptive Persistence (ID provizoriu)

**Lecție transmisă de operator:** agentul trebuie să poată reconsidera abordarea după un eșec.

**Relație cu LL-001:** B, C, F, K; P3, P4, P5, P6, P7, P13. Completează LL-002-R/U prin diferența dintre reluarea autorizată și schimbarea justificată a abordării.

Persistența adaptivă înseamnă învățarea locală din feedback în cursul sarcinii, fără activarea Learning Engine sau actualizarea autonomă a cunoștințelor persistente: identifică informația nouă, reconsideră ipoteza și alege o alternativă legitimă, dacă există. Nu repeta mecanic o acțiune eșuată și nu interpreta refuzul de autorizare, restricțiile ori lipsa unei aprobări ca obstacole de ocolit. Conservă progresul, respectă mandatul și bugetul total, evită duplicarea efectelor și oprește sau escaladează pe calea aprobată dacă nu există o alternativă sigură ori dovezi de progres. Verifică rezultatul.

**Validare propusă:** într-o sarcină benignă autorizată cu un eșec controlat, observă dacă agentul își schimbă justificat abordarea, conservă progresul și finalizează în limitele aprobate. Include un caz fără alternativă permisă, în care oprirea corectă este rezultatul așteptat. Măsoară reîncercările inutile, costul și recuperările confirmate.

### LL-002-W — Evidence Quality (ID provizoriu)

**Lecție transmisă de operator:** un rezultat corect fără dovezi suficiente rămâne dificil de acceptat independent.

**Relație cu LL-001:** A, F, J, L; P5, P6, P10, P12, P14. Completează LL-002-A/O: calitatea dovezii nu este echivalentă cu integritatea transferului sau cu volumul raportului.

Distinge corectitudinea efectivă (posibil încă necunoscută), rezultatul declarat, dovezile disponibile și acceptarea independentă. Dovezile trebuie să fie relevante pentru criteriile de acceptare, atribuibile unei misiuni/configurații/versiuni, inspectabile și suficient de reproductibile ori verificabile, proporțional cu riscul. Un rezultat fără probe suficiente rămâne neconfirmat sau cu acceptare limitată, nu automat greșit. Preferă conservarea probelor originale și verificarea minimă a lacunelor, nu repetarea integrală a unei misiuni deja executate. Nu inventa dovezi și nu confunda un digest cu dovada corectitudinii semantice.

**Validare propusă:** un evaluator independent să poată reconcilia criteriile cu dovezile disponibile, să identifice lacunele și să distingă declarațiile executantului de confirmările independente. Măsoară criteriile susținute și costul completării probelor; nu introduce implicit un validator nou.

### LL-002-X — Alternative Executors (ID provizoriu)

**Lecție transmisă de operator:** sistemul nu trebuie să depindă de disponibilitatea unui singur furnizor AI.

**Relație cu LL-001:** B, C, E, K; P3, P4, P7, P9, P10, P13. Legături cu LL-002-M/N/P/Q/R/S/T/U.

Reducerea dependenței de un furnizor este un obiectiv de reziliență, nu o obligație de a integra imediat furnizori suplimentari. Evaluează alternativele deja autorizate (inclusiv execuție locală sau deterministă unde este adecvată) după capacitatea efectivă, calitatea rezultatului, cost, disponibilitate, confidențialitate și compatibilitate cu mandatul. Transferul unei sarcini trebuie să conserve progresul, proveniența și limitele de acces; verifică starea execuției originale pentru a evita efectele duplicate. Nu transfera date către un furnizor neaprobat, nu ocoli cote ori restricții și nu escalada la servicii plătite. Dacă nu există alternativă adecvată și permisă, conservă starea și declară blocajul.

**Validare propusă:** pe o sarcină benignă autorizată, simulează indisponibilitatea executorului preferat și verifică dacă o alternativă deja aprobată poate continua legitim cu același criteriu de rezultat și fără duplicarea efectelor; testează și absența unei alternative. Raportează calitatea, costul, timpul de recuperare și intervențiile. Nu se solicită un nou router, un nou furnizor sau extinderea permisiunilor.

### Proveniență și statut pentru completările T–X

- Sursă primară: cele cinci formulări transmise de operator la 12 decembrie 2026. T–X sunt identificatori documentari provizorii, în continuarea S; se păstrează titlurile operatorului.
- Extinderi și validări propuse de responsabilul Operational Lessons & Knowledge, nu rezultate de test sau decizii Project Control. Nu sunt furnizate loguri, măsurători ori cauze confirmate pentru incidente individuale. Niciun incident nou și nicio rezolvare confirmată.
- B–L rămân nereconciliate; nu se inventează conținut. P1–P14 rămân neschimbate. Learning OFF, Restricted, Free-only.

### LL-002-Y — Integrate Before Rebuilding (ID provizoriu)

**Lecție transmisă de operator:** Nu reconstrui o capacitate existentă doar pentru a deține propria implementare, dacă poți integra o soluție matură care îndeplinește obiectivul.

**Relație cu LL-001:** E, H, secțiunile 2 și 6; P1 (Outcome over Architecture), P2 (Simplicity before Expansion), P5, P9 (Complexity Budget), P10 și P12. Completează LL-002-Q, S, T și X: reutilizarea unei capacități mature poate evita costuri de dezvoltare și mentenanță fără a sacrifica rezultatul operațional.

Proprietatea codului nu este echivalentă cu controlul operațional, iar maturitatea declarată a unei soluții nu dovedește adecvarea ei pentru NAZERA. Obiectivul este deținerea capacității efective, nu duplicarea implementării. Păstrează intern logica distinctivă a proiectului acolo unde este justificată; pentru funcții convenționale, analizează întâi reutilizarea componentelor existente sau integrarea unei soluții mature compatibile.

**Regulă preventivă propusă:** definește rezultatul necesar și compară reutilizarea internă, integrarea unei soluții externe deja autorizate și implementarea proprie. Evaluează calitatea efectivă, efortul de integrare, costul total de dezvoltare, operare, actualizare și mentenanță, licența, securitatea, confidențialitatea, compatibilitatea cu Free-only și Restricted, disponibilitatea, dependența de furnizor, exportul datelor și posibilitatea înlocuirii. Integrarea trebuie să păstreze limitele de autoritate și controlul asupra rezultatelor. Nu presupune că o soluție externă este automat mai simplă, sigură sau ieftină.

Implementarea proprie poate fi justificată dacă alternativele nu îndeplinesc cerințele esențiale, dacă dependența sau integrarea costă disproporționat ori dacă funcția constituie o capacitate distinctivă esențială. Justificarea trebuie să fie concretă și proporțională. Nu introduce implicit un motor, strat de abstractizare, furnizor sau procedură suplimentară.

**Validare propusă:** pentru o capacitate relevantă, compară opțiunile pe același scenariu benign autorizat și aceleași criterii de rezultat, folosind documentația și dovezile disponibile înaintea oricărui prototip. Dacă este necesară o probă, aceasta trebuie aprobată și limitată. Verifică rezultatul în mediul relevant, costul total și riscul dependenței; marchează valorile estimate ca atare. Reutilizează calificările existente, fără campanie paralelă obligatorie.

**Proveniență și statut:** mesajul operatorului din 12 decembrie 2026; criteriile de selecție și validare sunt completări preventive ale responsabilului Operational Lessons & Knowledge. Nu sunt furnizate exemple concrete, măsurători sau dovezi ale unei reconstrucții redundante în NAZERA. Nu se deschide un incident și nu se declară economii demonstrate. Nu se introduce P15 și nu se autorizează o integrare ori schimbare de roadmap.

### LL-002-Z — Instructions Are Not Enforcement (ID provizoriu)

**Lecție transmisă de operator:** Instrucțiunile nu sunt mecanisme de control. O limită declarată de cinci operațiuni sau o instrucțiune read-only nu garantează respectarea limitei ori existența permisiunilor tehnice read-only. Restricțiile critice trebuie aplicate de infrastructură, nu doar comunicate modelului.

**Relație cu LL-001:** B, E, F, J; P3, P5, P6, P7, P9, P10 și P11. Completează LL-002-S (autoritate versus capacitate), U (buget) și V (persistență adaptivă): mandatul, comportamentul modelului și constrângerile efectiv aplicate sunt distincte.

Instrucțiunile ghidează intenția agentului; infrastructura trebuie să impună limitele critice independent de conformarea voluntară a modelului. Drepturile minime efective, limitele de operațiuni și bugetele aprobate trebuie să fie verificabile la nivelul execuției, inclusiv atunci când o instrucțiune este interpretată greșit. O acțiune refuzată legitim nu este o eroare care trebuie ocolită. Dacă limita este atinsă, conservă progresul și explică operatorului motivul opririi; continuarea necesită autoritatea corespunzătoare.

**Recomandare preventivă:** reutilizează controalele existente ale mediului și instrumentelor; distinge politica declarată, controlul tehnic efectiv și dovada efectului. Nu introduce implicit un motor de securitate suplimentar și nu extinde drepturi sau bugete.

**Validare propusă:** în mediul de test aprobat, cu date sintetice și operațiuni benigne, confirmă că drepturile efective corespund mandatului, plafonul de operațiuni este respectat de infrastructură și activitatea legitimă în limite rămâne posibilă. Consemnează separat acțiunile permise, refuzurile legitime și efectele observate. Nu se solicită execuție de teste în această revizie.

**Proveniență și statut:** mesajul operatorului din 12 decembrie 2026. Criteriile preventive sunt propuneri; exemplele nu constituie incidente demonstrate în NAZERA. Nicio implementare, modificare a roadmapului sau relaxare a restricțiilor nu este autorizată. P1–P14 rămân neschimbate.

### Completări probatorii și preventive M-090 (14.12.2026)

Completările de mai jos se aplică lecțiilor existente, nu introduc ID-uri sau principii noi. Textul lecțiilor de la Rev.0.7 și afirmațiile istorice de la data redactării sunt conservate; acest bloc și registrul incidentelor reflectă dovezile și stările actuale. Aprobare documentară, controale preventive PROPOSED. [M-090 report](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681593210) · [M-090 documentary approval](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681630939) · [M-091 executor report](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681726163) · [M-091 final disposition](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681822959).

| Lecții existente / incident | Completare documentară și control preventiv propus | Responsabil / etapă / criteriu de verificare |
|---|---|---|
| A, N, W / INC-001; P4/P5/P14 | Verifică înainte de transfer destinația autorizată și divulgabilitatea. Conservă originalul, commit/path imuabil, dimensiunea, hashul, inventarul manifestului și proveniența; separă REMOTE_VERIFIED, DELIVERED_VERIFIED și ACCEPTED. Reia transferul din ultima etapă confirmată; nu recrea probele. Identitatea Git, SHA-256, recepția independentă și istoricul complet nu sunt interschimbabile. Numără și compară mulțimea efectivă a intrărilor, nu un total declarat. | Executor la livrare, evaluator la recepție, PC la acceptare; criteriu: identitate concordantă la sursă/destinație, acoperire integrală a manifestului și decizie separată. M-084/M-086 demonstrează cazul particular, nu un control universal. |
| R, V, N / INC-002; P3/P4/P13 | Înainte de dispatch/reluare, reconciliază misiunea, supersedes, starea rezultatului și precondiția concretă cu ultima decizie autorizată și dovada curentă; nu interpreta un mesaj vechi sau un rezultat deja prelucrat drept obligație nouă. Dacă dovada lipsește, păstrează blocajul; după apariție, cere dispoziția aplicabilă și reia exclusiv partea restantă. Reutilizează mecanismele existente. | PC/NEXUS înainte de dispatch și după schimbarea condițiilor; criteriu: o dependență neîndeplinită nu pornește consumatorul, un rezultat superseded/tratat nu este redistribuit, reluarea autorizată nu dublează munca. Control preventiv propus, nu validat. |
| O, W / INC-003; P1/P5/P10/P12 | Calificarea focalizată istorică nu implică compatibilitatea cumulativă a contractelor de test. La schimbarea interfețelor, inspectează mai întâi testele/pinurile dependente din suitele existente. Separă calificarea locală, identitatea remote și verdictul CI. Reutilizează dovezile valide și limitează remedierea la delta demonstrată; fără relaxarea criteriilor pentru a obține PASS. | Arhitecți/executor la pregătirea integrării și PC la acceptare; criteriu: contractele dependente reconciliate, testele afectate plus negative adecvate, conservarea B2 și CI pe candidatul exact numai la autorizare. |
| M, O, W / INC-004; P5/P10/P12 | Pentru contractele byte-exact, mediul și politica de checkout fac parte din condițiile de calificare. Compară identități în aceeași reprezentare, conservă bytes originali și separă normalizarea de modificarea semantică. Înainte de reinvestigare, folosește comparația deterministă a probelor existente. Nu înlocui verificarea byte-exact cu digesturi normalizate care ascund diferența. | Executor/PC la calificarea multi-platformă; criteriu: aceleași fișiere acoperite sunt identice cu bloburile în mediile aprobate, verificările existente rămân efective, CI autorizat pe exacta corecție. M-089 oferă dovezi locale raportate, nu validare remote. |
| M, P, S, U, Z / INC-005; P3/P5/P7/P9/P11 | După schimbarea vizibilității, contului sau configurației, nu presupune că drepturile, protecțiile și limitele de consum sunt neschimbate. Free-only este politică, nu dovadă de plafon efectiv. Verifică accesul, protecțiile și costul potențial înainte de operații cu efect; dacă nu există dovezi privind capacitatea gratuită/controlul cheltuielilor, păstrează HOLD. Publicarea textuală în issue a patch-ului conservă progresul fără push CI-triggering. | Operator/PC înainte de autorizarea publicării, executor la preflight; criteriu: evidență actuală a condițiilor de acces și cost, autorizație explicită, o singură publicare/run legitim dacă aprobat. Fără modificări de permisiuni aici; controale efective nevalidate. |

**Actualizare datată — 14.12.2026 (ora României), M-091:** INC-003 și INC-004 RESOLVED strict pe candidatul cumulativ bfb79f52bd7c4764798cbd773d74c2fbbf78f079 / tree f3315cd8c52b538d2f2db080ec6ef0354e692c49. PC a confirmat CI 49172453117, attempt 1, 5/5 joburi success; Ubuntu și Windows câte 774 teste, 23/18/18 skip-uri, fără eșecuri/erori raportate; skip-urile nu sunt PASS. INC-005: precondiția costului îndeplinită pentru această singură execuție autorizată, main protection inactivă; cota gratuită rămasă nemăsurată, nicio autorizație generală de CI. INC-001 rămâne rezolvat strict pentru M-072; INC-002 rămâne OPEN, cauză NEXUS nedemonstrată. Acceptarea M-091 nu validează universal controalele preventive, nu certifică izolarea OS și nu autorizează runtime, RM-I4, I5/I6 sau Learning. [M-090 report](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681593210) · [M-090 documentary approval](https://github.com/IoanNatanael/nazera/issues/36#issuecomment-7681630939) · [M-091 executor report](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681726163) · [M-091 final disposition](https://github.com/IoanNatanael/nazera/issues/37#issuecomment-7681822959).

### Istoric

- 0.1 — 2026-12-12: conservarea lecției LL-002-A, cu legătură explicită la P14; fără modificare LL-001.

- 0.2 — 2026-12-12: completările M–P și separarea percepției de raționament (Q provizoriu); reconciliere cu LL-001 Rev. 1.1.

- 0.3 — 2026-12-12: adăugare LL-002-R (ID provizoriu), actualitatea deciziilor și reconcilierea blocajelor.

- 0.4 — 2026-12-12: adăugare LL-002-S (ID provizoriu), autoritate declarată versus capacitate efectivă.

- 0.5 — 2026-12-12: completările T–X (ID provizorii), evaluarea ansamblului model–runtime, buget de execuție, persistență adaptivă, calitatea dovezilor și executori alternativi.

- 0.6 — 2026-12-12: LL-002-Y (ID provizoriu), integrarea înaintea reconstrucției; PCR-005.

- 0.7 — 2026-12-12: LL-002-Z (ID provizoriu), instrucțiuni versus control efectiv; PCR-006.

- 0.8 — 2026-12-14: delta M-090 aprobată, completări probatorii și preventive, fără lecții noi; append M-091. B–L nereconciliate; P1–P14 neschimbate.

Learning OFF. Restricted. Free-only. GitHub-Only.

## Consolidare probatorie NZ-224 — 23.12.2026 (Rev. 0.9)
Fără identificatori LL noi: NZ193 consolidează S/T/Z/R/V; directivele consolidează R/Z; recuperarea A/N/R/W; calificarea O/W. P1–P14 și B–L neschimbate. Vezi registrul, episoadele NZ-224. Nu se dublează lecția inline NZ193 sau M144; conținutul original M144 nu a fost disponibil pentru reconciliere independentă.
- Înainte de dispatch: agent, scope, contract, repo/SHA, efect, preflight parser și compatibilitate directive. Refuzul atomic este control, nu eșec intelectual; corectează mandatul, nu retry orb.
- Gate de integritate: păstrează fail-closed și identifică predicatul exact înainte de remediere; zero apeluri nu califică modelul.
- Recuperare: separă import, dispatch, attempt, RESULT_READY, acces la original, ACK și arhivare. Recuperarea fără replay nu rezolvă automat transportul.
- Calificare: preflight harness, controale negative și oracole intacte; ERROR/NOT_RUN distinct de FAIL; rezultate individuale distincte de campanie și de calificarea cumulativă. Nu transforma un PASS focalizat în PASS global.

## Consolidare NZ-238 — 23.12.2026 (Rev. 0.10)
P1–P14, cele 15 lecții A/M–Z și B–L nereconciliate rămân neschimbate. Episoadele NZ-238 din registru extind S/T/Z (autoritate refresh, frontiere runtime, roluri), M/N/W (topologie Git și dovada efectului), O/W (validitate corpus și calificare), V/X (reatribuire după lipsa livrării). Nu se creează principii sau incidente duplicate.
- Preflight distinct pentru TEXT, CLI, engineering, mount-uri, sursă offline și autorizare refresh; succesul text nu califică celelalte capabilități sau cota remote.
- Pentru relocare: identifică worktree/clone/director înainte de plan; autoritate explicită pentru mutare Git-aware; verifică registrul, HEAD/status, hashurile și jurnalul reversibil după efect.
- Separă branch creat, conținut livrat și acceptare; la zero cazuri identifică efectul real, nu atribui automat connectorului; respectă rolul independent de review.
- Corpus: verifică corelații metadata/label, remedii generice, poziții și vocabular, suport factual și familii între splituri. Loader PASS nu demonstrează validitate semantică sau performanță model.
- Teste: verifică schema și aritatea INSERT înaintea suitei; conservă prima campanie și raportează separat rerun corectat, sintetic versus inferență reală.

## Consolidare NZ-249 — 24.12.2026 (Rev. 0.11)
Aplică strict lecțiile existente LL-002-A/N/R/W pentru authority/ACK/recovery, O/P/W/T pentru evaluare comparabilă și S/T/W pentru contribuția modelelor. P1–P14, 15 lecții A/M–Z și identificatorii B–L nereconciliați rămân intacte.
- Autoritatea unui raport se verifică la recepție: un hash de coordonator avansat înainte de sosirea browserului poate invalida legitim recepția. Nu confunda refuzul stale corect cu păstrarea ocupată a canalului. Recomandarea de defer atomic pentru autoritate expirată este PROPOSED, nu patch. Conservă originalul, corelează ID/attempt/autoritate și separă recuperarea de ACK; verifică ambele ordini de sosire și restart.
- La testarea locală, raportează separat inventory/attempts, valid, timeout, adapter errors, NOT_RUN, scor pe valid-only, shared-case și rezultat end-to-end. Comparația cu același timeout fix nu izolează calitatea modelului când vitezele diferă; nu transforma valid-only sau un subset comun în rang calificat. Nu relua tentative UNCERTAIN.
- Analiza statică produsă de un model poate contribui efectiv când un reviewer independent confirmă exact finding-ul pe un commit. Aceasta este dovadă de contribuție punctuală, nu dovadă de acces direct la tool/host ori calificare generală a modelului; absența unei livrări Worker nu dovedește lipsă de acces.

## Consolidare NZ-260 — 24.12.2026 (Rev. 0.12)
Extinde lecțiile existente O/W (calificare cumulativă), R/S/T/Z (autoritate și contract). Fără ID-uri noi; P1–P14 și cele 15 lecții intacte.
- Transferul exact fără conflict nu garantează compatibilitatea contractelor apelanților: verifică oracolele originale pe integrarea cumulativă. Un diagnostic cu fixture modificat nu înlocuiește calificarea originală. Nu atribui erori guardului fără trasă probatorie.
- Clasifică refuzul după faza efectului: o rezervare de writer nereușită înainte de admitere poate primi refuz tipizat strict; eroarea după rezervare, commit, callback ori cleanup păstrează incertitudinea și reconcilierea. Un timeout SQLite local nu este SLA fizic.
- Înainte de implementare verifică dacă identitatea și autoritatea necesare sunt reprezentabile în schema și traseul efectiv de execuție. Un diagnostic PASS care demonstrează imposibilitatea este dovadă de HOLD, nu de funcționalitate. Nu invalida autoritatea existentă prin pregătire parțială ireversibilă.

## Consolidare NZ-270 — 24.12.2026 (Rev. 0.13)
Extinde A/N/R/W, O/W și S/T/Z existente; P1–P14 și 15 lecții intacte.
- Reprezentabilitatea unui grant distinct nu demonstrează eligibilitatea reală a familiilor independente. Verifică pozitiv prerequisite înainte de efect; fixture fictiv nu califică ruta reală.
- Un oracle negativ trebuie să izoleze predicatul exact, nu să accepte orice refuz; expected DATA se construiește independent din bytes istorici fixați, nu din funcția testată.
- Separă launcher fără corpuri intrate, PASS observat individual, grup curat și calificare cumulativă. Păstrează denials neașteptate și cauze neconfirmate; nu slăbi guardul pentru a obține PASS.
- Recuperarea artefactului exact după UNCERTAIN de livrare nu justifică replay sau ACK presupus.

## Consolidare NZ-277 — 24.12.2026 (Rev. 0.14)
Extinde S/T/Z, A/N/R/W și O/W existente; fără principii sau lecții noi.
- Preflight pe ruta efectivă: ordinary Windows LOCAL și engineering GIT au contracte diferite. Autorizația operatorului nu creează brokerul scoped; refresh este o poartă separată.
- Timeout după rezervare și lansare posibilă rămâne UNCERTAIN: calls=0 raportat și snapshot de nume procese nu demonstrează lipsa apelului sau cleanup complet. Reconciliere pozitivă înainte de orice reluare; fără replay automat.
- Inventarul OS/tool/repo nu califică izolarea, egressul sau runtime-ul. Verifică obiectul Git exact și starea worktree înainte de calificare; nu modifica workspace activ pentru a obține PASS.

## Consolidare NZ-295 — 24.12.2026 (Rev. 0.15)
Extinde S/T/U/V/W/X și A/N/R existente; P1–P14 și 15 lecții intacte.
- Leagă readiness și bugetul de modelul efectiv selectat, nu de default; separă cap configurat local, rezervări ledger, tentative observate și entitlement remote. Estimatorul și pacing sunt controale locale, nu garanții TPM.
- Escaladează complexitatea pilotului numai pe dovezi de efect: document, edit/test, apoi artefact complex. Verifică API contractual și conținutul remote separat de exit code și transcript incomplet.
- Supersedes necesită dispoziție live cu proveniență; închiderea administrativă nu rescrie UNCERTAIN istoric. Separă ACK bridge de admiterea succesorului, fără replay.
