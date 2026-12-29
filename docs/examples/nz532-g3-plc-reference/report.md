# G3-PLC în smart metering: robustețe existentă și valoarea diagnosticului offline

**Referință documentară din surse primare publice, consultate la 29.12.2026 UTC.** Nu este măsurătoare, implementare, certificare sau rezultat de funcționare într-o rețea reală.

**Întrebarea:** ce mecanisme există deja în G3-PLC narrowband, ce poate adăuga legitim un diagnostic offline și ce dovezi ar permite o afirmație de îmbunătățire?

G3-PLC folosește comunicația OFDM narrowband pe linii electrice, sub 500 kHz; standardul acoperă PHY și stratul de legătură. [Scope și Annex H introductiv](https://www.itu.int/dms_pubrec/itu-t/rec/g/T-REC-G.9903-202105-I%21Amd1%21SUM-HTM-E.htm).

**Concluzie:** robustețea este deja tratată în PHY, MAC și rutare. Un diagnostic util nu reinventează aceste mecanisme; trebuie să evidențieze cauze probabile ale degradării, să cuantifice incertitudinea și să demonstreze separat orice efect asupra livrării cadrelor.

## 1. Versiuni și limite ale lecturii normative

Catalogul ITU-T, actualizat 18.09.2026, afișează ca fiind în vigoare baza G.9903 (08/2017, aprobată 13.08.2017), Amd.1 (05/2021), Cor.1 și Amd.2 (03/2023) și, distinct, Amd.3 și Cor.2 (08/2026, ambele aprobate 29.08.2026) **prepublicate**. [E01](https://www.itu.int/rec/T-REC-G.9903) [E02](https://www.itu.int/rec/T-REC-G.9903-202608-P!Amd3/en) [E03](https://www.itu.int/rec/T-REC-G.9903-202608-P!Cor2/en)

Amd.3 are acces integral restricționat TIES; pentru Cor.2 catalogul indică acces gratuit, dar deschiderea textului integral nu a reușit. Nu am ocolit restricții. Prin urmare, clauzele tehnice de mai jos sunt verificate în textul public al **ediției 08/2017 și Amd.2 (03/2023)**, nu prezentate ca audit exhaustiv al tuturor modificărilor din 2026. Amd.1 introduce Annex H, nu Amd.2; acesta din urmă extinde broadcast-ul și profilul hibrid. [E04](https://www.itu.int/dms_pubrec/itu-t/rec/g/T-REC-G.9903-202105-I%21Amd1%21SUM-HTM-E.htm) [E05](https://www.itu.int/rec/dologin_pub.asp?id=T-REC-G.9903-202303-I%21Amd2%21PDF-E&lang=e&type=items#page=3)

[Pagina e-publicației Amd.2](https://www.itu.int/epublications/publication/itu-t-g-9903-2017-amd-2-2023-03) nu a furnizat text lizibil la deschiderea directă. Am citit clauzele din PDF-ul oficial de 334 pagini, accesibil prin [catalogul exact Amd.2](https://www.itu.int/rec/T-REC-G.9903-202303-I!Amd2/en), aprobat 09.03.2023, ediția 4.3/ITU unique ID 11.1002/1000/15162. Numerotarea în referințe este cea a clauzei și a paginii fizice PDF (1-based), cu pagina tipărită între paranteze. Extragerea amendamentului conține urme de revizie, deci nu deduc valori implicite noi sau formule complete din suprapuneri. Nu am descărcat/instalat software, nu am accesat conturi, echipamente sau date de client.

## 2. Mecanisme existente și interpretarea corectă

| Nivel | Dovadă documentară | Ce rezultă pentru diagnostic (inferență) |
|---|---|---|
| PHY – recuperare erori | §7.9/7.9.3: FEC Reed–Solomon + convoluțional, repetiție ×4 în robust; ×6 în super robust pentru FCH. [E06](https://www.itu.int/rec/dologin_pub.asp?id=T-REC-G.9903-201708-I%21%21PDF-E&lang=e&type=items#page=31) | Robustețea are un cost potențial de timp/throughput. Compară utilizarea modului în paralel cu livrarea, nu doar SNR. |
| PHY – mask vs map | §7.15: mask statică PAN-wide, tonuri nule; map adaptivă pentru payload între vecini, tonuri inactive cu date dummy; robust utilizează tonurile permise, fără a elimina masca. [E07](https://www.itu.int/rec/dologin_pub.asp?id=T-REC-G.9903-201708-I%21%21PDF-E&lang=e&type=items#page=41) | Nu confunda o restricție spectrală cu o decizie adaptivă de alocare. Diagnostic nu înseamnă schimbarea măștii. |
| Adaptarea legăturii | Amd.2 §7.15 și §9.3.5.2.2: estimare per purtătoare, modulare/codare adaptivă, schimb de informații TMR până la expirarea intrării vecinului. [E08](https://www.itu.int/rec/dologin_pub.asp?id=T-REC-G.9903-202303-I%21Amd2%21PDF-E&lang=e&type=items#page=45) | O mapare schimbătoare sau veche poate fi indiciu, nu probă de cauză. |
| Observabilitate PHY/MAC | §7.17.1.3, tabel 7-26: CarrierSNR și LQI; LQI agregă calitatea pachetului primit. [E09](https://www.itu.int/rec/dologin_pub.asp?id=T-REC-G.9903-201708-I%21%21PDF-E&lang=e&type=items#page=49) | Medii bune pot ascunde probleme locale; pentru cadre nerecepționate nu inventa SNR/LQI. |
| MAC – fiabilitate | §9.3.1.5 și §9.3.2.5: ARQ cu ACK/NACK, retry limitat; lipsa răspunsului așteptat nu separă canalul prost de coliziune (§9.3.1.1). [E10](https://www.itu.int/rec/dologin_pub.asp?id=T-REC-G.9903-201708-I%21%21PDF-E&lang=e&type=items#page=74) | Separă lipsă ACK, NACK, backoff și final failure. Un scor diagnostic nu dovedește o interferență anume. |
| Rutare | Annex B §B.1, Annex D §D.4: metrică compusă și LOADng la cerere, mentenanță la evenimente. [E11](https://www.itu.int/rec/dologin_pub.asp?id=T-REC-G.9903-201708-I%21%21PDF-E&lang=e&type=items#page=186) | Analizează stabilitate și cost end-to-end, deoarece o rută lungă poate masca degradarea unui singur link. |
| Hybrid, numai dacă implementat | Amd.2 Annex H §H.7.2.3.2, H.7.3–4: rezervă condiționată PLC/RF, probing opțional, deduplicare best-effort; H.8.2–3 cuantifică și limitează selecția. [E12](https://www.itu.int/rec/dologin_pub.asp?id=T-REC-G.9903-202303-I%21Amd2%21PDF-E&lang=e&type=items#page=293) [E13](https://www.itu.int/rec/dologin_pub.asp?id=T-REC-G.9903-202303-I%21Amd2%21PDF-E&lang=e&type=items#page=317) | Contorizează separat primary/backup și trafic duplicat; nu compara un profil PLC simplu cu Hybrid activ ca și când singura diferență ar fi algoritmul candidat. |

Cerințele de spectru/putere aparțin G.9901, nu sunt autorizație de a transmite sau schimba parametri în teren. Rezumatul oficial al G.9901 Amd.1 (04/2023) și catalogul edițiilor sunt referința [E14](https://www.itu.int/ITU-T/recommendations/rec.aspx?lang=en&rec=15245); limitele numerice regionale și certificarea nu au fost auditate aici.

**Ce spune industria, distinct de normativ:** G3 Alliance descrie aceste funcții în prezentarea tehnologiei [E15](https://g3-alliance.com/technologies/), caracterul opțional și adaptiv al profilului PLC/RF [E16](https://g3-alliance.com/technologies/hybrid-plc-rf-2/), și relevanța pentru smart metering în condiții dificile ale canalului [E17](https://g3-alliance.com/smart-metering-2/). Acestea sunt afirmații ale organizației de standardizare/promovare, nu rezultate independente ale experimentului nostru. Nu preluăm niciun procent de acoperire, rată de citire, prag SNR de marketing sau cost comercial ca dovadă a unui câștig.

## 3. Ce poate adăuga un diagnostic offline (ipoteză de lucru)

- Unificarea seriilor temporale dintr-un simulator sau din trasee strict sintetice: emisie/recepție, LQI/SNR când există, mapă și modulație, evenimente ARQ, rută, timp/coadă. Datele lipsă rămân lipsă. Compararea sensurilor link-ului, ferestrelor de timp și schimbărilor de rută; explicații interpretabile, scor cu încredere și opțiune de abținere.
- Corelarea degradării în timp cu evenimentele cunoscute ale simulatorului, separând **ipoteze** precum canal selectiv, degradare temporară, trafic concurent, schimbare de rută. Cauza nu este identificată unic din LQI sau retry; etichetele de adevăr sunt cele predefinite independent de algoritm.
- Raport cu ferestre suspecte, dovezi și incertitudine explicită, prioritizarea investigațiilor ulterioare. Nu emite comenzi, nu interoghează contoare, nu generează semnale RF/PLC, nu alterează MAC/PHY, nu recomandă o mască nereglementată. Dacă doar citește același log, **nu poate modifica retrospectiv probabilitatea de livrare**.

## 4. Plan reproducibil (PLANNED NOT_RUN)

Două ipoteze **separate**:
1. **Diagnostic:** baseline = metode simple transparente, prestabilite din aceiași contori disponibili; candidat = analiză temporală/multivariată pe exact aceleași fișiere. Compararea pe etichetele simulatorului ținute ascuns până la evaluare. Nicio diferență în cadrele livrate/retry/latency înregistrate; beneficiul este calitatea diagnosticului.
2. **Performanța comunicației:** numai într-un viitor simulator validat și izolat, baseline = același stack G3-PLC cu toate funcțiile standardizate relevante active; candidat = același stack/firmware, cu o singură intervenție logică autorizată în simulator, bazată pe diagnosticul testat, în limite normativ verificate. Altfel nu există test de îmbunătățire a comunicației. Fără echipament/rețea/semnal real. Un profil Hybrid constituie stratum separat cu aceeași configurație pe ambele brațe.

**Variabile blocate în fiecare pereche:** versiunea simulator/stack/firmware (hash), bandplan, mască și restricții PSD, topologie, atenuare/impedanță/model canal și starea inițială, calendarul de zgomot în timp, trafic oferit, dimensiune payload, direcție, deadline, număr noduri și configurație MAC/PHY/rutare. Păstrează configurația PICS dacă există. Folosește aceleași realizări de canal/zgomot/trafic și seed-uri preînregistrate; ordinea A/B randomizată; reset integral al stării dintre perechi. Repetă independent pe regim **curat**, canal selectiv și regimuri sintetice cu zgomot/interferență (inclusiv variabil în timp), plus congestie fără degradare PHY ca martor negativ. Regimurile sunt numai modele offline, nu instrucțiuni de perturbare a rețelei.

Estimare inițială propusă: minimum 30 de **perechi independente** per regim, nu 30 de cadre din același run. Dimensionarea definitivă din variația unui pilot separat și efectul minim util preînregistrat. Separă calibrarea pragurilor/seed-urile de setul de evaluare ținut deoparte; documentează eșecurile, indisponibilitatea câmpurilor și fiecare excludere, fără selecționare post-hoc.

| Metrică | Definiție pentru experiment |
|---|---|
| Livrare | Cadre unice recepționate până la deadline / cadre oferite integral în interval; separat PHY/MAC/end-to-end, deduplicare și pierderi. |
| Retry și overhead | Număr de reîncercări per cadru oferit și per livrat; separat rute, backoff/primary/backup; număr de probe/controle/duplicări și goodput util. |
| Latență | Timp de la oferire la prima livrare unică, mediană și p95 dintre livrate; deadline misses/pierderi separat, nu dispar din evaluare. |
| Diagnostic | False-positive rate = ferestre curate marcate eronat / ferestre curate eligibile; recall pe anomalii etichetate; precision, timp de avertizare, abțineri și acoperirea evaluabilă. Ferestre cu date lipsă se raportează separat, nu sunt etichetate automat curate. |

**Regulă de acceptare propusă:** înainte de date, definește praguri absolute de utilitate, false alarms și marja de non-inferioritate pentru livrare/latency/overhead pe fiecare regim. Raportează numitori, valori brute, diferența pereche candidat−baseline și intervale de încredere 95% pe run/seed sau bootstrap grupat la nivel de run (nu presupune cadre independente); regimurile distinct, plus cel mai slab rezultat. Dacă intervalul nu susține efectul minim sau costul depășește marja, concluzia rămâne neconfirmată. Nu afirmăm câștig de PDR dintr-un scor mai bun; nu generalizăm din simulator către rețea fizică.

Set minim de dovezi viitoare: manifest configurație/hash/versiuni, generator/seed-uri, trasee sintetice brute cu timestamp și etichete, mapare pentru evenimente absente, oracole independente, raport A/B reproductibil, loguri eșecuri/excluderi și intervale. Fișiere fără payload/identificatori de client, fără date de contoare reale. Reproducerea independentă pe alt set de seed/topologie și verificarea modelului față de standard sunt precondiții pentru orice afirmație mai largă; test fizic/certificare ar necesita mandat și laborator autorizat separat, nu este propus aici.

## 5. Întrebări de inginerie pentru următoarea etapă

1. Ce câmpuri de observabilitate expune efectiv simulatorul/firmware-ul și cum disting absent, expirare și zero?
2. Poate clasifica un caz de congestionare separat de degradarea PHY la aceleași rate de retry, cu o rată de alarme false acceptabilă?
3. Când devine veche estimarea vecinului, cum se schimbă modulația și cât timp durează revenirea? Care este referința independentă?
4. Pe aceeași topologie și încărcare, costul recomandărilor/overhead-ului rămâne sub marja prestabilită? Separat PLC-only și Hybrid.
5. Ce clauze ale Amd.3/Cor.2 și cerințe regionale/PICS trebuie reverificate înaintea oricărei afirmații de conformitate a unei versiuni actuale?

**Limite:** data exactă a publicării paginilor Alliance nu este afișată; textul integral 2026 nu este calificat, versiunea implementată, fenomenele canalului, calibrările, măsurătorile și rezultatele nu sunt cunoscute. Nicio rată empirică sau procent de îmbunătățire. **PUBLIC-SOURCE DESK RESEARCH VERIFIED / EMPIRICAL CLAIM UNCONFIRMED / PLANNED NOT_RUN.**

## 6. Catalog de dovezi

[sources.json](sources.json) este un array JSON tipizat de 18 obiecte, un obiect per element de dovadă (același document poate susține mai multe clauze). Câmpuri exacte: `id`, `source_identity`, `title`, `publisher`, `version`, `url`, `locator`, `support`, `claim_kind` string; `date` string ISO YYYY-MM-DD (dată aprobare pentru standarduri, dată update pentru catalog) ori null dacă neafișată; `accessed_utc` string ISO YYYY-MM-DD, zi de acces UTC, fără oră inventată. `claim_kind`: STANDARD_STATUS (metadate/stare/acces, E18 explicit limitat), STANDARD_SUMMARY, STANDARD_REQUIREMENT (clauze citite), ALLIANCE_STATEMENT (nu normativ / nu validare independentă). Locatorul fixează secțiunea/pagina în document. `support` este parafrază originală, nu citat și nu rezultat empiric. Secțiunile 3–5 sunt inferențe și plan, nu fapte atribuite surselor. E01–E18 sunt verificări punctuale, nu 18 studii experimentale independente.
