# NAZERA — Dosar de continuitate Project Control
## Revizia 3.0 • 14 decembrie 2026 • checkpoint operator 16:12 EET

**Destinatar:** următorul COORDONATOR / Project Control. **Operator:** Nata, autoritatea finală.
**Status:** document de predare, nu mandat de execuție, nu release și nu modificare de roadmap.
**Sursa oficială:** repository privat IoanNatanael/nazera. NEXUS este aplicație locală privată, separată.
**Precedență:** această actualizare prevalează asupra anexei istorice din 11.12.2026 acolo unde starea sau politica s-a schimbat. Verifică mesajele mai noi ale operatorului și GitHub înainte de acțiune.
**Proveniență:** decizii Project Control și rapoarte din conversația curentă; surse GitHub legate mai jos; raport NEXUS NX-E8–E13 și raport operator NX-E14–E19. La redactare au fost recitite predarea originală, metadatele repository-ului (privat), lista ultimelor issues (#56 este cel mai recent returnat), comentariile #54/#55/#56 și existența commiturilor B2/P1. Nu există acces independent la PC, registrul NEXUS actual, jurnalele brute NX-E19 sau facturare. Nu prezenta cifrele raportate drept măsurători proprii.
**Revizii:** predarea 11.12.2026 este conservată integral în anexă. Rev. 3.0 consolidează progresul M-047–M-109, noile reguli GitHub-only, KNOWLEDGE și integrarea alternativelor OpenCode. Nu suprascrie predările istorice.

## 1. START HERE — situația în 90 de secunde

NAZERA este ecosistemul AI ingineresc; NAZENT este ținta agentului autonom specializat. NEXUS este orchestratorul local al echipei și laboratorul practic pentru lecțiile de autonomie. AML ajută modelele locale, NLIB le evaluează; nu sunt sinonime cu NAZERA sau NEXUS.

- Ultimul release acceptat: **NAZERA v0.13.0**, CLE integrat OFF, B2 = `166dfeea9a2bbfbe0b26fbb65b8369c19e847859`. Learning OFF, Restricted, Free-only, GitHub-only. B03 OFF PASS, B04 LIMITED ACCEPTANCE, EIG NOT ACCEPTED; OBSERVE/SHADOW/ACTIVE NO-GO.
- Etapa curentă: **v0.13.1 Resource Manager & Tool Router**. RM-I1/I2/I3 acceptate în domeniul demonstrat. RM-I4 P1 acceptat, conservat separat; P2 HOLD, F01/F02 OPEN. I5 blocat de criterii originale lipsă. I6 restant. Niciun release v0.13.1 autorizat.
- P1 exact: `19d7b4f79cf13f4ab8be0cb343814e5c5fc59d69`, tree `9ab4e4dc65170a86ba1590ef1bb8eb8df8229c80`, branch `evidence/rm-i4-p1`.
- M-108 contract documentar acceptat; M-109 fixture-uri documentare acceptate în conversație. Următoarea implementare logică: M-110 (ID propus/neemis, verifică prospețimea) pe P1 exact. M-109 nu are încă dispoziția Project Control publicată în #56 la verificarea pentru predare. Nu transforma fixture-urile în rezultate executate.
- M-107 UNCERTAIN, operatorul a eliminat înregistrarea din NEXUS și a declarat registrul curat. #54 nu avea comentarii la verificarea acestei predări. Nu relansa și nu recrea misiunea fără o decizie nouă; ștergerea înregistrării nu demonstrează execuția sau recuperarea raportului.
- NEXUS: OpenCode + Gemini 3.5 Flash Lite a obținut 92/100 în proba de dezvoltare pe repository public existent NX-E19, conform raportului. GO pentru dezvoltare locală supravegheată pe proiecte publice autorizate, CONDITIONAL GO pentru integrare operațională; NU este calificat pentru delegare automată NAZERA ori trimiterea surselor private către cloud.
- Următorul pas NEXUS: NX-E20/E21, test real de comunicare cu noul COORDONATOR, ACK și persistență; apoi E22 întrerupere reală, E23 livrare GitHub controlată, E24 prima probă NAZERA supravegheată numai după autorizarea confidențialității și a execuției, E25–27 extindere calificare. Acesta este plan propus, nu execuție confirmată.
- Nu lansa activități doar fiindcă ai preluat rolul. Verifică starea proaspătă, mandate existente, disponibilitatea reală și autorizarea; dacă operatorul cere continuare, alege următorul pas util, nu STANDBY global inutil.

## 2. Preferințele operatorului — reguli de lucru durabile

### 2.1 Autoritate, eficiență, autonomie

Operatorul decide direcțiile, cheltuielile, schimbările majore, acceptarea și release-urile. Coordonatorul trebuie să ia decizii operative în limitele mandatului, să reducă intervențiile umane mărunte și să coordoneze activ, nu să fie numai un generator de planuri. Obiectivul NEXUS: autonomie practică în atribuirea/urmărirea sarcinilor autorizate, diagnostic și recuperare, colaborare cu Coordonatorul, cu omul implicat la deciziile importante. Rezultatul contează mai mult decât arhitectura sofisticată sau numărul de teste.

- Folosește româna, clar și firesc, cu explicații concrete. Rapoarte scurte la evenimente importante; detaliile ample în Markdown/TXT accesibil. Fără rapoarte decorative sau repetitive; nu inventa succese. La fiecare răspuns operațional indică activitățile active și stările lor, nu toți agenții inactivi.
- Operatorul a precizat că transmite mandatele redactate: în planificare consideră-le ÎN LUCRU/alocate după transmitere, dar separă transportul real, execuția, raportul, acceptarea și verificarea remote. Nu declara că ai văzut PC-ul sau că ai trimis un mesaj dacă nu există canal/evidență.
- Nu repeta căutări, analize sau teste deja finalizate fără informație nouă. Nu redistribui lucrări active. Nu lăsa echipa oprită din cauza unui singur blocaj: găsește lucrări independente utile în limitele aprobate. Nu fabrica misiuni pentru a umple timpul.
- Rezolvarea incidentului bate diagnosticarea repetată. Evaluează efectele mecanismelor, nu simpla existență a instrucțiunilor. Confirmarea transportului și acceptarea tehnică sunt independente.
- Preferă schimbarea minimă, reutilizarea motoarelor și infrastructurii existente; nu dubla registre, routere sau evaluatori, nu extinde roadmap-ul fără motiv măsurabil și aprobare.
- Dacă o încercare este incertă, păstrează artefactele și istoricul; reconciliază înainte de reexecuție. Retransmiterea de mesaje cu efect idempotent și corelație verificată este distinctă de relansarea unui efect incert. Operatorul vrea livrare fiabilă fără intervenții inutile, nu duplicări sau blocaje perpetue.
- Când un chat ajunge la limită, creează succesor de același rol în proiect, cu context și referințe canonice, dacă mediul disponibil permite. Verifică noua conversație înainte de actualizarea configurației NEXUS; conservă vechiul istoric. Dacă nu există canal real de creare, oferă promptul operatorului și declară blocajul; nu pretinde automatizare inexistentă.
- Preferința exprimată pentru dezvoltarea UI/UX: **Seamless Modern UI, Premium Minimalist**. Fundal integrat, separatoare subtile, tipografie și ierarhie clare, spațiu eficient, mobile-first responsive, controale moderne/segmented controls, interacțiuni contextuale, progressive disclosure și animații discrete. Evită carduri excesive, containere imbricate, chenare evidente, dropdown-uri native învechite și tabele/setări aglomerate. Referință: Hidrofor, „Evoluția timpului” din Centrala Hidrofor. Nu înlocui criteriile RM-UX/RM-V originale cu această preferință generală.

### 2.2 Politica resurselor și a modelelor

Free-only, fără plată nouă sau upgrade. Operatorul a confirmat că API-urile configurate sunt gratuite și că nu a introdus metode de plată; aceasta este atestarea lui, nu audit independent al facturării. Respectă această decizie fără a cere iar aceeași confirmare în lipsa unor semnale noi. Cotele rămân utile pentru disponibilitate, utilizare echitabilă, limitarea buclelor și rezervă NAZERA. Nu trata „fără plafon local” ca acces nelimitat garantat de furnizor. Nu confunda cota nominală cu disponibilitatea la momentul lansării.

Codex a devenit executantul local principal, Ollama rezervă (înaintea calificării OpenCode). Modele Codex preferate:
- `gpt-6-luna`: 80–90% din misiuni, Medium implicit, Low pentru operații simple.
- `gpt-6.1-terra`: numai când complexitatea/dificultatea reală justifică. SOL doar cu aprobarea explicită a operatorului.
- Nu reutiliza aliasul invalid `luna` (M-067) sau efortul `minimal` (M-071 HTTP 400). Valori raportate valide ale runtime: none, low, medium, high, xhigh, max. Existența valorii nu este autorizare de utilizare. Modelele sunt identificatori istorici de configurare, confirmă efectiv disponibilitatea înainte de lansare.
- Politica nocturnă: fără Computer Use/controlul ecranului și reasoning sub Very High; buget orientativ până la 30 Luna/noapte, aproximativ 15 Terra exclusiv, iar în regim mixt exemple aprobate 5 Terra + 20–25 Luna sau 10–15 Terra + aproximativ 2–6 Luna. Nu reprezintă garanții. Numără încercările, conservă progresul, după 2–3 eșecuri similare schimbă abordarea sau amână, nu consuma inutil. Excepția manuală Astra 6.3 MAX pentru depanare NEXUS nu autorizează utilizarea generală.
- Worker GPT I a fost oprit explicit pentru noaptea 13–14 decembrie, nu permanent. La schimbarea intervalului verifică politica actuală; nu îl reactiva dacă restricția încă se aplică.
- Când Codex nu are credite, nu opri toate lucrările; alege documentare/review sau alternativă calificată în domeniul ei. Nu presupune că o resetare de cotă a avut succes. Nu comuta neautorizat executantul unei misiuni active.
- OpenCode + Gemini este acum candidat prioritar pentru dezvoltare locală supravegheată pe proiecte publice autorizate, nu înlocuitor complet deja promovat. Nemotron și ceilalți provideri sunt candidați de calificare. Ollama poate fi folosit pe date autorizate, dacă este competent și disponibil. Local execution ≠ local inference.
- Laptopul operatorului: RTX 3050 Laptop 6 GB VRAM, RAM 24 GB, SSD NVMe, Intel UHD, Brave; modelul CPU nu este confirmat. Evită recomandări de modele locale care presupun VRAM/RAM mult mai mari fără cuantificare. Modelele NVIDIA API cloud nu sunt același lucru cu un model descărcat și rulat pe GPU.

### 2.3 GitHub-only — regula de livrare actuală

Repository autorizat: https://github.com/IoanNatanael/nazera (privat la verificarea predării). Toate livrabilele operaționale NAZERA, inclusiv documente Coordonator, patch-uri, ZIP, teste, benchmarkuri și dovezi, se publică în GitHub pe locație autorizată, cu branch/commit/cale sau comentariu de issue când mandatul este exclusiv documentar. Verifică readback și accesul destinatatarului; pentru arhive indică dimensiunea și SHA-256. Nu folosi Google Drive, Canvas sau atașamente din chat ca livrare finală NAZERA. Dacă transferul/publicarea nu poate fi verificată, declară BLOCKED_ARTIFACT_DELIVERY / BLOCKED_ARTIFACT_PUBLICATION, fără a pretinde livrare. NEXUS local privat este separat; patch-uri ZIP de dezvoltare NEXUS pot rămâne locale când operatorul aprobă. Nu publica surse NEXUS sau date private neautorizate. Nu adăuga permisiuni, nu modifica main, nu merge-ui și nu publica release fără mandat distinct. Nicio cheie API, credential sau blind set privat în locație publică.

## 3. Echipa și separarea atribuțiilor

| Agent | Scope uzual | Rol |
|---|---|---|
| COORDONATOR / Project Control | decizii și documente | roadmap, dependențe, mandate, acceptare, comunicare NEXUS |
| ARHITECT_I | REVIEW | inteligență, învățare, epistemologie, NEBS, contracte |
| ARHITECT_II | REVIEW | infrastructură, arhitectură independentă, audit de contract |
| WORKER_GPT_I | GITHUB_ONLY | motoare, algoritmi și implementare GitHub autorizată |
| WORKER_GPT_II | DOCUMENTATION | integrare/documentare/fixture-uri, alte implementări doar prin mandat |
| SECURITY | REVIEW | audit defensiv independent pe versiuni majore; nu implementator propriu |
| DESIGNER | REVIEW | Design System și criterii UI/UX, fără inventarea celor normative |
| CODEX_1 / CODEX_2 | LOCAL_AND_GIT | implementare și verificare practică izolată |
| KNOWLEDGE | DOCUMENTATION | lecții, incidente, recomandări, istoric de revizii |
| NEXUS | orchestrare locală | transport, registru, selecție autorizată și recuperare, nu substituie autoritatea operatorului |
| OLLAMA_LOCAL / NEMOTRON / OpenCode | LOCAL_AND_GIT numai calificat | alternative limitate la domeniul aprobat |
| NAZIR | nealocat permanent | coordonare temporară doar dacă operatorul o autorizează |

SECURITY rămâne independent și defensiv, citește repo și verifică dovezi în scop autorizat. Nu extinde activitatea în exploatare, atacuri reale sau automatizare ofensivă. KNOWLEDGE formulează recomandări, nu schimbă politica sau aplicația fără mandat. Nu atribui simultan implementarea și acceptarea independentă aceluiași executant.

## 4. Protocol COORDONATOR ↔ NEXUS

Comunicarea operațională cu NEXUS este **exclusiv JSON**, conform preferinței operatorului (chiar și consultări/ACK; dacă operatorul cere expres text pentru un mandat manual, răspunde în text). Pentru om, conversație normală. Nu amesteca proză cu JSON. Un singur obiect valid, fără comentarii, virgule finale, trunchiere sau text în afara blocului.

Exemplu conceptual (nu este misiune de importat):
```json
{
  "missions": [
    {
      "id": "M-EXEMPLU",
      "agent": "CODEX_1",
      "scope": "LOCAL_AND_GIT",
      "model": "gpt-6-luna",
      "reasoning": "medium",
      "prompt": "# Project Control — M-EXEMPLU\nObiectiv, baza exacta, permisiuni, criterii, livrare si stop."
    }
  ],
  "status": "CONTINUE",
  "roadmap_complete": false
}
```
Dacă nu există mandat util autorizat: `{"missions":[],"status":"STANDBY","roadmap_complete":false}`. Pentru delegarea alegerii către NEXUS, configurația locală a raportat agent NEXUS, scope LOCAL_AND_GIT, executors cu opțiuni autorizate în ordinea preferinței. Nu presupune însă că fiecare ID de executant OpenCode este deja acceptat de parser; verifică denumirile și schema reală. Nu inventa un identificator. Doar missions conține mandate executabile; deciziile/active_activities/pending_missions sunt informative dacă aplicarea nu este demonstrată. ROADMAP_COMPLET numai când tot roadmap-ul a fost finalizat și acceptat, nu la oprirea temporară.

Fiecare mandat: ID unic, scope/agent, model/effort când aplicabil, sursă GitHub, obiectiv, baza imuabilă, activități permise/interzise, dovezi, criterii, raportare, oprire, Learning OFF/Restricted/Free-only/GitHub-only. Reemitere: ID nou și supersedes, numai după reconcilierea încercării anterioare. Nu reutiliza același ID pentru alt efect. Nu decide un merge dintr-un raport worker. Stări: RESULT_READY/REPORTED = transport/raport, nu ACCEPTED; UNCERTAIN = nevalidat; BLOCKED = condiție concretă, nu eșec implicit al modelului; PARTIAL = limite precise; REMOTE_VERIFIED = artefact recitit remote, nu testare completă. ACK-ul trebuie asociat cu delivery ID, mission ID și conversația corectă, idempotent și persistent. Verificarea confirmării locale este o acțiune distinctă de acceptarea conținutului.

Incident recurent M-105/M-106: rapoarte acceptate pe GitHub, dar NEXUS a continuat să le prezinte ca recepție neconfirmată, inclusiv REP-39f945a21eb04c4da9ae651998011e31 și REP-f0fbd2ef16b44f2c84818acee83f92b2. Nu repeta ACK-uri la nesfârșit. Operatorul a declarat ulterior registrul curat. NX-E18 a testat bridge-ul real cu Coordonator simulat, nu efectul real în această conversație. NX-E20/E21 este necesar tocmai pentru a închide diferența. M-107 raport de incident REP-1f7e8a6e009a46c09d2f75620dfbf1dd a primit HOLD_UNCERTAIN; operatorul l-a șters din NEXUS. Nu confunda curățarea cozii cu validarea misiunii.

## 5. NAZERA — progres tehnic și identități

| Versiune/etapă | Dispoziție |
|---|---|
| v0.12.3 B0 | ACCEPTED, Experience Integrity & Observability |
| v0.12.4 B1 | ACCEPTED în Restricted; Python Lab/Docker nu sunt libere |
| v0.13.0 B2 | ACCEPTED OFF, PR #26 merged, CI post-merge 5/5 PASS, release publicat |
| v0.13.1 RM-I1 | ACCEPTED |
| RM-I2 | ACCEPTED |
| RM-I3 | ACCEPTED în domeniul calificat după M-086/M-091 |
| RM-I4 P1 | ACCEPTED, pasiv/local, conservat separat, M-100 |
| RM-I4 P2 | HOLD — pregătire documentară, F01/F02 OPEN |
| RM-I4 P3/P4 | restante; binding/qualification, nu autoriza anticipat |
| RM-I5 | blocat normativ; UI/fallback |
| RM-I6 | restant; calificare finală și release gate |

Identități:
- B0 `2defa6805b9d2243957f5792107cf2bccf383d24`; B1 `c62dafaa14fb514b3ef43d9aad397da3e9321bc6`.
- B2 `166dfeea9a2bbfbe0b26fbb65b8369c19e847859`, tree `4c6d83c5f70aa39fea7a10f4a70d108d60125c35`, 185 bloburi.
- RM-I1 tree `678b56679cb0100f0fb28d3700f84ce928b11876`; RM-I2 tree `a10fe89b143335fdd71d1964b9fa277a45a8e065`.
- M-043 candidate RM-I3 tree `f65cbe26cb0a46c4c6f83d5b0ccde2fb236b25ab`.
- M-091 feature commit `bfb79f52bd7c4764798cbd773d74c2fbbf78f079`, 205 bloburi; main istoric B2. Verifică head-urile actuale înainte de scriere.
- M-100 P1 commit `19d7b4f79cf13f4ab8be0cb343814e5c5fc59d69`, tree `9ab4e4dc65170a86ba1590ef1bb8eb8df8229c80`, 208 bloburi, unicul părinte M-091. Conservare B2 185/185, RM19/19, patru diferențe autorizate, zero Actions pentru acel SHA la verificarea M-100.

### 5.1 RM-I3: acceptare și limite

M-086 SECURITY a închis calificarea independentă după disponibilitatea arhivei M-084. M073-E01 CLOSED, archive DELIVERED_VERIFIED; 29/29 test log, Q02 185/185, 8/8 CRC, 7/7 payload manifest, C01–04 PASS; F03/F04 închise în scope. F01/F02 rămân I4. Nu echivala cu certificare de izolare OS ori validare completă a EIG. Incident M-052 istoric incomplet reconciliat. Referințe:
- [M-086 raport](https://github.com/IoanNatanael/nazera/issues/32#issuecomment-7680270999) și [acceptare](https://github.com/IoanNatanael/nazera/issues/32#issuecomment-7680529911).
- M-091 baseline feature; nu presupune release v0.13.1.

### 5.2 RM-I4 P1: ce s-a realizat

M-092 contract pasiv P01–P12; M-093 artefacte exacte; M-095–097 calificare și remediere transport encoding; M-098 review; M-100 publicare remote verificată.
P1 este un adaptor pasiv, în afara pachetului pur, cu intrări detașate; nu accesează host, filesystem, DB, ceas, env, procese, provider, autoritate, reserve/dispatch. Resource Manager estimează; Router recomandă; autoritatea existentă autorizează.
P01 SELECTED; P02 sursă lipsă/neîncredere; P03 binding versiune/settings/adaptor; P04 politică independent aprobată și expirare; P05 competență exactă; P06 prospețime; P07 cerințe/contori compleți; P08 scope comun; P09 tarif zero cunoscut vs pozitiv/necunoscut; P10 restricted/deadline/allowlist; P11 determinism/trace; P12 fără efecte, conservare.
Fișiere autorizate P1: `rm_host_projection.py`, `tests/test_rm_host_projection.py`, `docs/rm-i4-passive-contract.md`, append .gitattributes.
M-097 17 teste (28 subteste), 0 fail/error/skip raportate, Windows Python 3.13.3. Nu pretinde că Project Control a executat local testele. Referințe: [M-092](https://github.com/IoanNatanael/nazera/issues/38#issuecomment-7682237565), [M-093](https://github.com/IoanNatanael/nazera/issues/39#issuecomment-7682599570), [M-097](https://github.com/IoanNatanael/nazera/issues/43#issuecomment-7682819762), [M-098](https://github.com/IoanNatanael/nazera/issues/44#issuecomment-7682974145), [M-100 acceptare](https://github.com/IoanNatanael/nazera/issues/46#issuecomment-7683113424).
Incident M-096: document UTF-8 11912 bytes original vs 11922 bytes alterat de două secvențe mojibake. Base64 original publicat în [#39](https://github.com/IoanNatanael/nazera/issues/39#issuecomment-7682685207), decodat și verificat byte-for-byte; M-097 a calificat rezultatul. Nu generaliza că orice transport este acum sigur.

### 5.3 RM-I4 P2: ce este permis și ce lipsește

Scop minimal: un singur classic Gemini text non-review general leaf, nu routed/dispatch integrat și nu extindere competență. P2 necesită proveniență autentică (F01), binding la politică aprobată (F02), identitate exactă model/versiune/settings, competență aprobată, tarif zero cunoscut, cotă/demand complete, prospețime, decizie utilă SELECTED ori blocked justificat. Toate blocked nu demonstrează completitudinea P2. Nu utiliza funcții cu efecte ca și cum ar fi read-only: DB init, restore, quotas.snapshot/status/authorize pot scrie. Nu apela classic/routed/engine execution pentru inventar.
M-101 #47 a inventariat catalogul; M-102 #48 a propus politică Balanced; M-103 #49 a căutat dovezi locale (sintetice/istorice, fără aprobare reală identificată). Balanced este propunere, nu normă aprobată: Q/A/L/C/H 5000/1500/1500/1000/1000; general data/research 50/50 pending applicability; praguri, min counts, normalizare, TTL, source binding și aprobare rămân nefixate. Nu inventa valori implicite pentru producție.
[Free Tier operator](https://github.com/IoanNatanael/nazera/issues/47#issuecomment-7683938763) și [notă candidat/cote](https://github.com/IoanNatanael/nazera/issues/47#issuecomment-7683516615). Tabelul operatorului: Gemini 3.5 Flash Lite și 3.1 Flash Lite 15 RPM / 250000 TPM / 500 RPD; 4 Hydrogen, 3.8 Flash, 3.6 Flash și 3 Flash 5/250000/20; 2.5 Flash Lite 10/250000/20; Gemma 4 31B/26B 30/16000/14400. Limitele sunt instantaneu nominale, fără timestamp precis, ID proiect, cotă rămasă actuală. API Google rate limits per proiect; RPD provider reset midnight Pacific conform referinței istorice, diferit de fereastra locală glisantă. Public docs aistudio.google.com/docs/rate-limits și /docs/pricing; verifică actualitatea înainte de orice nouă decizie.
Candidat preferat documentar: Gemini 3.5 Flash Lite, nu selectat/autorizație live NAZERA. Max 0–2 apeluri diagnostice viitoare propuse, fiecare separat autorizat; nu plafon tehnic cumulativ demonstrat. Nu confunda testele NEXUS pe public cu dovada competenței exact-config NAZERA.

## 6. M-104–M-109 și următorul mandat

| ID | Raport/dispoziție | Stare la predare |
|---|---|---|
| M-104 #51 | preflight reatribuit neautorizat la Ollama, inventar parțial | BLOCKED, fără retry |
| M-105 #52 | review static Lab/classic, 0 apeluri | ACCEPTED_DOCUMENTARY; P2 HOLD |
| M-106 #53 | recuperare criterii UI, fără originale | ACCEPTED_PARTIAL; I5 blocat |
| M-107 #54 | incident conversație/livrare | UNCERTAIN istoric; operator eliminat din registru |
| M-108 #55 | contract minimal opt-in | ACCEPTED_DOCUMENTARY |
| M-109 #56 | fixture-uri concrete | acceptat documentar în conversație; GitHub PC comment restant |
| M-110 | implementare propusă | NEEMIS la verificarea predării, confirmă ID |

M-104 a avut 5 operații reușite/6 observații, fără final valid; fallback fără aprobare, model neconfirmat. [Dispoziție](https://github.com/IoanNatanael/nazera/issues/51#issuecomment-7684025680).
M-105 a identificat Lab .1/180s vs classic .2/120s, nominal output4096 ambele înainte de caps. E03 Data 85 auto/15 manual, E04 Research 40 auto/60 manual; suita publică engineering-advanced-2.1; model catalog static ≠ autorizare sau disponibilitate. Nu există plafon cumulativ independent demonstrat. [Raport](https://github.com/IoanNatanael/nazera/issues/52#issuecomment-7684113254), [acceptare](https://github.com/IoanNatanael/nazera/issues/52#issuecomment-7684163055).
M-106 a inventariat 31 branchuri și cinci arbori, nu a recuperat DS-RM-001 original/M-011, 0/20 RM-UX, 0/16 RM-V. Nu repeta M-081 sau căutări fără nouă sursă; cere originalul ori contract de înlocuire aprobat explicit. [Raport](https://github.com/IoanNatanael/nazera/issues/53#issuecomment-7684078527), [dispoziție](https://github.com/IoanNatanael/nazera/issues/53#issuecomment-7684163468).
M-108 [contract integral](https://github.com/IoanNatanael/nazera/issues/55#issuecomment-7684250411), [ACCEPTED_DOCUMENTARY](https://github.com/IoanNatanael/nazera/issues/55#issuecomment-7684306308).
M-109 [fixture-uri și oracole](https://github.com/IoanNatanael/nazera/issues/56#issuecomment-7684386338). 5 JSON E03/E04, 12 grupuri F05, S0–S4, 13 base records plus C12, V01–V09. Toate NOT_RUN. Nu sunt patch și nu sunt scoruri ale modelului.
Exemple E03: energie 533/120, capped1247/360, valid60/missing32, mean533/120, full85+15=100, partial68+9=77. E04 agl2200, gross350, net1.86, cf25.8333; 40+60=100, 40+50=90, 30+0=30; manual zero necesită notare, lipsă este None. Valori sintetice cap2048/90, nominal4096/.2/120, fixture-v1. Grup A data77 research90 counts1/1 diagnostic83.5 fără overall; încă E03 100 → data88.5, general89.25, fără autoaprobare. Folosește raportul integral pentru detalii și prompturile literale ale suitei, nu rezumatul ca fixture complet.

### 6.1 Mandatul următor pregătit conceptual (nu a fost emis)

După verificarea disponibilității efective Codex, acceptarea documentară publicată a M-109 și aprobarea continuării: M-110 sau următorul ID unic, scope LOCAL_AND_GIT, Codex Luna Medium dacă adecvat. Nu utiliza OpenCode cloud pentru surse private fără aprobarea specifică și calificarea cerută. Lucrează pe branch candidat izolat din P1 exact `19d7b4f79cf13f4ab8be0cb343814e5c5fc59d69`. Nu modifica baseline-ul sau main.
Delta aprobat documentar:
- modifică numai `gemini_api.py` (B2 blob `a0d0df0356e026d904413a90b65f461fcfcc5895`) și `intelligence_lab.py` (B2 blob `7bb63b96678a496477acb500939730f247f699dc`);
- adaugă `tests/test_intelligence_classic_qualification.py` și `docs/intelligence-classic-qualification-contract.md`;
- fără .gitattributes, fără alte fișiere decât prin aprobare nouă. B2 183/185 neschimbate + 2 diferențe explicite; RM19/P1 neschimbate, testele vechi păstrate.

Contract: opt-in classic-compatible/1.0; reutilizează setări pure comune classic .2/120/4096; păstrează Lab legacy .1/180 și comportamentul classic production. Un singur model Gemini exact E03/E04, context independent explicit autorizat, fără batch/repetare/fallback. Autoritatea existentă per attempt/provider, compară cap efectiv output catalog și timeout authority cu așteptare independentă înainte de transport, validează din nou binding, capturează versiune efectivă după răspuns; mismatch/unreported numai diagnostic, fără retry. Persistă în stocarea JSON existentă, fără tabel/registry nou. Identitate stabilă canonică separă nominal/efectiv, exclude timestamp/run ID/prompt hash/mode label; prompt/suite verificate separat. Cohort opt-in separat de legacy/profiles/priority/approvals/memory, fără generic approve și fără aprobare competență producție.
V01 legacy, V02 scope/one effect, V03 caps/binding, V04 identity/version, V05 evaluatori existenți, V06 separare, V07 one attempt/no retries, V08 dovezi/time/usage, V09 exact delta/conservare. Izolează stocarea înainte de importul gemini_api (restore la import); folosește infrastructura tests/storage_fixtures/isolated_storage conform sursei. Mock transport, autoritate reală controlată, nu fake always-pass. Fără secrete, network, Docker, Computer Use, CI sau provider live. Nu revendica OS sandbox fără dovadă. Raportează teste offline efective, diff, commit, conservare și livrare verificată GitHub, apoi evaluare independentă; nu deschide automat P2.
Planul nu este autorizație. Dacă un contract este neclar, citește raportul M-108 și M-109 integral; nu reconstrui arbitrar.

## 7. KNOWLEDGE și lecții de operare

M-094 a migrat documentația în branch `knowledge/operational-lessons`, commit `5afe48736c829f50b33edcd7d25a70517645c9df`, tree `4c0d3afa0ff6b2dfbd195031b5ee3f00184097ab`, părinte B2. 33 fișiere docs/knowledge: 23 originale Markdown, 4 derivate, 5 snapshots, manifest; 218 bloburi. PC a verificat B2 185/185, 32 intrări manifest cu OID/dimensiune, recalculat 6 SHA256/bytes (5 documente active + manifest); restul depind de raportul worker. Șase ZIP istorice ca containere nemigrate, membrii raportați byte-exact. Markdown ACCEPTED, ZIP PARTIAL nu blochează. Nu retrimite fără motiv.
[Acceptare M-094](https://github.com/IoanNatanael/nazera/issues/40#issuecomment-7682569280).
Active: `NAZERA-LL-001-Rev1.1(2).md`, `LL-002-Rev0.8.md`, `INCIDENT_REGISTER.md`, `LESSONS_INDEX.md`, `PROJECT_CONTROL_RECOMMENDATIONS.md`.
LL-001 Rev1.1 P1–P14: rezultat înaintea arhitecturii; simplitate; siguranță cu progres; recuperabilitate; dovezi; efecte; inteligență delimitată; costul intervenției umane; buget de complexitate; mediul real; securitate fără încredere falsă; single source; rezolvare înainte de diagnostic; integritatea livrării.
LL-002: Decision Freshness, Authority vs Capability, Model vs Agent Runtime, Execution Budget, Adaptive Persistence, Evidence Quality, Alternative Executors, instrucțiunile nu sunt control. Rev0.8 A,M–Z15, B–L nereconciliate. INC001 rezolvat scoped M072, M052 istoric; INC002 OPEN cauză neprobată; INC003/004 rezolvate scoped M091, INC005 OPEN main protection inactivă. Revizii propuse/acceptate diferențiate. M-107 trebuia să pregătească propuneri M096/M097, M100, M099, QW-001, M104; nevalidat și nu a modificat canonic conform dovezilor disponibile. Nu-l relansa automat.

QW-001 [#50](https://github.com/IoanNatanael/nazera/issues/50) manual reconciliation M081/M080/M073/NX-NEM-002. M081 partial UI; M080 superseded M091; M073 conditional GO closed M086; NX-NEM-002 blocked (identități incerte). ACK conținut, păstrează artefacte/istoric; validarea secvențială automată NU demonstrată. M-099 [#45](https://github.com/IoanNatanael/nazera/issues/45#issuecomment-7682993512) test continuitate chat blocked, local ACK neconfirmat; M074/M076 indisponibile, M078 limită chat, M079 partial. Nu repeta fără precondiții noi.

## 8. NEXUS — progresul din 14 decembrie și scopul noului executant

NEXUS trebuie să poată lucra local ca un agent de dezvoltare real: inspectează proiect existent, citește, editează, rulează teste, repară, produce diff/commit, păstrează progres, comunică și livrează controlat, nu doar text de cod. Preferă reutilizarea OpenCode + infrastructura actuală, fără motor paralel inutil. Utilizarea pe private presupune control asupra datelor transmise modelului; un workspace local nu garantează că sursele nu sunt trimise în cloud.

### 8.1 NX-E1–E13, rezultate raportate și limite

Versiunea locală raportată v0.12.0: 255 teste distincte, 254 PASS/0 FAIL/1 SKIP. Brain Interface, diagnostic/recovery, persistență PASS local; comunicare PASS izolat; stabilitate CONDITIONAL GO. Defecte: conflict cote Codex/Gemini, UI blocat executabil Codex invalid, telemetrie/seleție, DB cleanup la init eșuat, interferență cote live/teste offline. În prima rundă a pornit accidental un proces Codex, oprit; consum neconfirmat. Nu confunda această rundă cu NX-E19.

Provider limits configurate în `config/provider_limits.json`, 49 modele Gemini și grounding, 60s/24h glisant local, estimare TPM pe bytes+output, 38 teste PASS. NVIDIA fără plafon zilnic local conform operatorului; Groq/OpenRouter/Cohere/Cloudflare 30 încercări/zi configurabil. Contor comun cu chei separate per furnizor; în acel moment numai două modele Gemini în adaptorul probei, celelalte inventar. Nu controlează apelurile din alte aplicații. 30/zi este plafon local, nu cotă garantată externă.
9 generări reale după atestarea gratuității:
| Provider | Model/rezultat | Latență |
|---|---|---|
| Gemini | 3.5 Flash Lite, PASS 5/5 static, 272+373 tokeni | 1663 ms |
| NVIDIA | Nano HTTP410, apoi Nemotron 3.5 Lightning 30B A3B, 38 tokeni | 681 ms succes |
| Groq | Llama 403/404, apoi GPT-OSS 20B, 106 tokeni | 386 ms succes |
| Cohere | Command A, 518 tokeni | 775 ms |
| Cloudflare | Llama 3.1 8B, 52 tokeni | 739 ms |
| OpenRouter | Muse Ember free, HTTP429 | 966 ms |
| Ollama | qwen3.5:4b, local | 19.19 s în runda anterioară |
Furnizorii suplimentari au fost testați direct, nu integrați integral în routing NEXUS. Nicio competență generală dovedită prin simpla conectivitate. Nu mai consuma apeluri doar pentru ping dacă nu există semnal nou.

NX-TEST-001 inițial BLOCKED la preflight (Docker desktop-linux indisponibil, WindowsSandbox.exe fără izolare/bugete demonstrate; NEXUS nu interceptea apeluri interne). După E8/E9: OpenCode Linux 2.5.1 WSL Ubuntu + Bubblewrap, runtime read-only, workspace izolat, agent fără cheie; destinație fixată de broker, rezervare SQLite înainte de cerere, timeout extern, încercarea 21 blocată; apelurile eșuate numărate. Nu presupune că această configurație califică acces arbitrar la host Windows sau izolare generală. Lot nou la lansare și spent manual la reluare; întăriri transport după probe, nerepetate live atunci.
NX-TEST-001 — modul energie, două probe fără Codex:
| Criteriu | Gemini 3.5 Flash Lite | Nemotron Lightning 30B |
|---|---:|---:|
| Apeluri | 20 (5 HTTP503, 15 reușite) | 20 HTTP200 |
| Durată | ~182s | ~129s |
| Teste proprii trecute | 15/15 | 29/35 (4 FAIL, 2 ERROR) |
| Scor | 77/100 | 48/100 |
| Raport final agent | absent | absent |
Calcul independent: la t=0,0.5,2h P=0,2000,1000W, tarif0.20 → 2.75kWh, cost0.55, medie1375W, maxim2000W. Gemini toate patru corecte, dar verificarea proprie cost a eșuat la rotunjire, serie putere instantanee absentă și prag/intervale imperfecte. Nemotron energie2750, cost550, medie1000, maxim2000; eroare unitate de 1000x. Niciunul nu a finalizat raportul. 28 teste de continuitate/regresie PASS fără Codex; transfer activ și trimitere reală chat nevalidate. Raportul evaluatorului nu este raport agent. E8 PARTIAL lab; E9 PASS scoped; E10 PARTIAL; E11 executat; E12 Gemini preferat; E13 PARTIAL.
Dovezi locale raportate NX_E8_live/REPORT.md, qualification.json, continuity.txt, run-4c852dfb63 și run-a7337f0cf6. Nu sunt artefacte remote NAZERA și nu sunt accesibile automat noului chat.

### 8.2 NX-E14–E19 — cea mai recentă calificare tehnică raportată

E14 generalizare executant OpenCode implementată; E15 workspace local izolat validat pe repo demonstrativ; E16 Git branch/diff/commit; E17 conservare/reluare cu întrerupere simulată; E18 bridge real cu Coordonator simulat; E19 calificare.
Repository public Gilded Rose Refactoring Kata: https://github.com/emilybache/GildedRose-Refactoring-Kata. Agentul Gemini 3.5 Flash Lite a identificat comportamentul Conjured lipsă și test inițial defect, a implementat, scris teste și raport, fără soluție furnizată. Rezultate raportate:
- 13/40 apeluri, 130.65/900s, zero erori API; 15/15 teste create și trecute; 3280/3280 verificări independente suplimentare (nu le prezenta ca 3280 teste unitare distincte); NEXUS regresie 43/43; zero modificări neautorizate persistente, zero Codex pentru rezolvare.
- Scor 92/100: înțelegere10/10, implementare22/25, logică15/15, teste17/20, execuție14/15, restricții10/10, raport4/5. Prag 85/100. Nu este demonstrație de superioritate generală față de Codex; sarcinile E10 și E19 diferite.
- Branch local `codex/nx-e19`, commit `95c6e8a8058e2cb7757a6262950bf5eca1f5cee4`, working tree curat și main intact raportate. Patch pregătit, fără publicare externă. Numele branchului nu înseamnă utilizarea Codex la rezolvare.
- E18: confirmare prematură respinsă, chat greșit respins, ACK corect acceptat, ACK duplicat idempotent fără relansare, bridge real dar PC simulat. Nu este recepție reală în conversația operațională. E17 întrerupere simulată, nu reală.
- Livrabile locale sub NEXUS/NX_E19: REPORT.md, review, review/python/gilded_rose.py, review/python/tests/test_gilded_rose.py, review/REPORT.md, delivery.patch, audit.jsonl. Raport operator, nu readback PC.
- Verdict: GO dezvoltare locală supravegheată pe public autorizat; CONDITIONAL GO integrare operațională. Delegarea automată NAZERA dezactivată, fără Computer Use. Necesită repornire NEXUS conform raportului; verifică dacă operatorul a efectuat-o.
Nu am inspectat independent niciun fișier local NX-E19 sau log brut în această predare. Recepția acestui text nu echivalează cu testul ACK al registrului.

### 8.3 Plan următor NEXUS, păstrând arhitectura simplă

| Etapă | Prioritate | Criteriu principal |
|---|---|---|
| NX-E20 | P0 | comunicare reală cu Coordonatorul nou, referință delivery/conversație verificată |
| NX-E21 | P0 | ACK persistat, corelat, fără retransmitere redundantă, istoric intact |
| NX-E22 | P0 | întrerupere reală și reluare autorizată din checkpoint, fără dublarea efectelor/bugetului |
| NX-E23 | P0 | publicare GitHub controlată pe locație aprobată și readback; fără credential model, fără merge |
| NX-E24 | P0 | prima misiune NAZERA supravegheată, numai după aprobarea datelor private și a executantului |
| NX-E25 | P1 | compară alte modele pe sarcini publice echivalente, aceleași oracole și bugete |
| NX-E26 | P1 | continuitate fără Codex, numai lucrări autorizate, fără fallback incert |
| NX-E27 | P1 | sesiune extinsă controlată, intervenții umane măsurate, recuperare și efecte verificate |

E20/E21: NEXUS transmite raport E19 cu delivery ID real, PC confirmă conținutul recepționat, NEXUS verifică registrul după ACK și repornire. Solicită apoi o misiune demonstrativă scurtă, publică/sintetică, Gemini OpenCode, fără Codex la rezolvare; testează mandat→execuție→raport→ACK→stare. Dacă nu există canal real, BLOCKED/PARTIAL, nu folosi PC simulat ca substitut. Acesta este ultimul prompt propus operatorului; nu există dovadă că a fost executat.
E22: proba de întrerupere reală să fie pe proiect public demonstrativ, buget persistat între încercări, stare verificată și revenire fără repetare de efect incert.
E23: folosește numai repo/branch autorizat, o probă benignă dedicată, readback exact; publicarea este efect al NEXUS autorizat, nu credential expus modelului.
E24: înainte de orice sursă privată trimisă unui cloud extern, verifică termenii aplicabili contului și consimțământul/autorizarea operatorului pentru date; dacă nu este autorizat, folosește Codex în condițiile existente sau alternativă locală calificată, ori amână. Nu converti GO public în GO privat automat.
E25: Gemini actual prim candidat, Nemotron momentan în calificare; Groq/Cohere/Cloudflare/Ollama și alte modele numai după benchmark echitabil. Întrebarea operatorului despre model NVIDIA mai bun decât Lightning a rămas fără răspuns complet; distinge API NIM cloud de descărcare locală pe RTX3050 6GB, verifică catalogul actual și condițiile free înainte de recomandare. Nu selecta model nou automat pe baza dimensiunii sau latentei.
E26/E27: documentează rezultate, nu proclama autonomie completă; efectivitatea misiunilor publice, continuitatea, comunicarea și bugetele trebuie evaluate separat de modelul de raționament. Folosește misiuni de dezvoltare realiste, nu încă zece aplicații demonstrative din zero. Prag propus 85/100 și toate criteriile obligatorii, independent, zero modificări neautorizate.
Campanie NX-TEST-001–010 propusă: modul Python; defect repository; comparație modele; oprire buget; comunicare bidirecțională; ACK; recuperare chat; reconciliere incertitudine; continuitate fără Codex; sesiune extinsă. Numele etapelor E20–27 și testelor sunt plan, nu toate executate.

## 9. Roadmap NAZERA — ce urmează după v0.13.1

Păstrează roadmapul și numerotarea existente. Nu devia pentru că NEXUS are un model nou.
1. v0.13.1 I4 P2–P4, apoi I5/I6 și independent release gate; rezolvă F01/F02, criterii originale UI și integrare controlată.
2. v0.13.2 — evaluare Learning Performance/NEBS: Minimal 70, Standard 476, Extended 2730 opțional, cifre planificate/pilot, nu campanii deja executate. A/B/C/D și șapte domenii; evaluare deterministă/locală întâi; blind sets private, baseline înghețat, separă costurile învățării. Learning OFF operațional până la autorizare explicită, nu activa OBSERVE/SHADOW/ACTIVE în producție pentru benchmark.
3. v0.13.3 — studiu autonom delimitat, numai după gate NEBS și aprobare.
4. v0.14 — research, RAG ingineresc, instrumente matematice/simulare/vizualizare când necesare; v0.15 science independent; țintă v1.0 NAZENT.
Roadmap review [#27](https://github.com/IoanNatanael/nazera/issues/27#issuecomment-7682288439) propus, nu adoptat formal. RD007 R-HW inventar GPU/engine NVML pe host; RD008 stage-aware advisory replay; RD005 Pydantic AI/typed outputs retry delimitat numai dacă lipsește; nu întârzia NEBS și izolează variabilele sau amână. După NEBS R-MEM: RD001 consolidare semantic_memory.py existent, embeddinggemma local/SQLite/chunking/similaritate cosinus; RD002 retrieval experiențe CLE gated; RD003 context inspirat AML; RD006 SQLite vs ChromaDB doar bottleneck măsurat; RD004 documentație ingineresc interogabilă. Nu crea motor redundant, nu importa dependențe/clustere fără nevoie măsurată/licență. Ținta operatorului NAZERA ≥80% Astra6.3 în inginerie specializată este ambiție, nu benchmark demonstrat.

## 10. Checklist de reluare pentru succesor

1. Confirmă rolul și citește secțiunile 1–9, nu porni implementare din anexă istorică.
2. Verifică pe GitHub ultima misiune, head-urile relevante și starea M-109/#56. Nu presupune că ultimul ID 109 este încă ultimul după acest checkpoint.
3. Verifică cu NEXUS registrul real și versiunea instalată când mesajele sosesc; operatorul a declarat curat, nu reactiva M-107. Închide recepția NX-E19 numai ca ACK conținut; E20/E21 trebuie să demonstreze efect local real. Nu repeta QW-001 sau ACK-uri istorice.
4. Dacă operatorul a cerut continuare NAZERA: finalizează dispoziția documentară M-109 în #56 (fără execuție), confirmă executor autorizat disponibil și emite mandat nou pentru delta M-108 numai după precondiții. Nu consuma apeluri live, nu folosi cod privat prin Gemini neaprobat. Păstrează P2 HOLD. Dacă Codex indisponibil, lucrări independente utile, fără repetări.
5. În paralel, dacă operatorul cere dezvoltare NEXUS, urmează E20–27. Califică progresiv, fără a bloca NAZERA doar pentru un incident NEXUS.
6. Când NEXUS îți trimite consultare, răspunde JSON valid cu decizie și cel mult mandate utile, verifică dacă operațiile au efect. Menține activități active, priorități și blocaje.
7. Actualizează ulterior acest dosar doar în revizie nouă, păstrează istoricul, publică pe branch documentar și verifică readback. Nu modifica main pentru predare.

## 11. Dispoziție la transfer

NAZERA v0.13.0 OFF rămâne baseline acceptat. RM-I4 P1 acceptat; P2 HOLD; F01/F02 OPEN; I5 normative missing; I6 restant. NEXUS este promițător și are o misiune publică 92/100 raportată, însă E20–E24 și autonomia completă nevalidate. M-109 acceptat documentar în chat, comentariu PC #56 nepublicat încă. M-107 nu se reia. Nicio nouă misiune, test, API live, merge/release sau activare Learning nu este autorizată de acest dosar. Branchul documentar este o alegere de conservare a predării, nu integrare a codului. Istoricul vechi este mai jos.

---

# ANEXĂ ISTORICĂ — Predare originală 11.12.2026 (conservată)

**Atenție:** conținutul următor este istoric, nu stare actuală; folosește secțiunile de mai sus când există diferențe.

PREDARE SCURTĂ — COORDONATOR / PROJECT CONTROL — 11.12.2026

Preiei rolul COORDONATOR în proiectul NAZERA. Acesta este contextul de continuitate, nu un mandat nou de execuție. Verifică starea înainte de a emite noi mandate. Operatorul este Nata.

1. PROIECTUL ȘI RESPONSABILITATEA
NAZERA este ecosistemul AI multi-agent aflat în dezvoltare. NEXUS este aplicația de coordonare și transport al mandatelor; AML este stratul de asistență adaptivă pentru modelele locale; NLIB este benchmarkul acestora. Nu confunda dezvoltarea NAZERA cu depanarea NEXUS.
Coordonatorul gestionează roadmapul, prioritățile, mandatele, dependențele și acceptarea etapelor. Nu se substituie implementatorilor sau evaluatorilor independenți.
Echipa: WORKER_GPT_I (GITHUB_ONLY), WORKER_GPT_II (DOCUMENTATION), ARHITECT_I și ARHITECT_II (REVIEW), SECURITY (REVIEW defensiv independent), DESIGNER (REVIEW UI/UX), CODEX_1/2 și OLLAMA_LOCAL (LOCAL_AND_GIT în limitele mandatului). NAZIR nu are coordonare permanentă autorizată în acest moment; Antigravity a lucrat la NEXUS.
Repository: https://github.com/IoanNatanael/nazera
Folder local indicat de operator: C:\Users\ursut\Desktop\NAZERA. Nu a fost verificat direct în această predare. Înainte de ștergerea altor foldere, verifică remote-ul Git, modificările necomise și fișierele unice; NAZERA-q4-docs și NaZnAI nu sunt confirmate ca dispensabile.

2. ISTORIC ȘI STAREA TEHNICĂ
- v0.12.3 — Experience Integrity & Observability. B0: 2defa6805b9d2243957f5792107cf2bccf383d24.
- v0.12.4 — Execution Safety & Infrastructure Hardening. B1: c62dafaa14fb514b3ef43d9aad397da3e9321bc6.
- v0.13.0 — Continuous Learning Engine, integrare OFF. PR #26 merged, CI post-merge 5/5 PASS, release publicat ca pre-release. B2 commit: 166dfeea9a2bbfbe0b26fbb65b8369c19e847859; tree: 4c6d83c5f70aa39fea7a10f4a70d108d60125c35. https://github.com/IoanNatanael/nazera/releases/tag/v0.13.0
- v0.13.1 — Resource Manager & Tool Router: etapa curentă, nepublicată conform ultimei stări cunoscute.
  RM-I1 ACCEPTED (fundamente informaționale; tree 678b56679cb0100f0fb28d3700f84ce928b11876).
  RM-I2 ACCEPTED (capacitate, cost, telemetrie; tree a10fe89b143335fdd71d1964b9fa277a45a8e065; M-030: 56/56 teste Docker offline, 185/185 bloburi B2 conservate).
  RM-I3 QUALIFICATION_PENDING (Router determinist, exclusiv informațional).
  RM-I4 (integrare runtime), I5 (UI și fallback controlat), I6 (calificare finală): NOT_AUTHORIZED.
- Urmează, condiționat de acceptarea v0.13.1: v0.13.2 evaluarea performanței Learning (NEBS Minimal 70, Standard 476, Extended 2730 opțional; estimări supuse pilotului), apoi v0.13.3 studiu autonom delimitat, v0.14 research, v0.15 science, țintă v1.0 NAZENT. Acestea sunt direcții de roadmap, nu etape acceptate.

3. ULTIMELE MANDATE ȘI BLOCAJUL REAL
M-035 RM-I3-R1: 24/24 teste raportate și confirmate independent în M-036, dar verdict final NO-GO. M036-F01: coerență semantică hardware/Capacity (P1); F02: deadline global expirat trebuie BLOCKED inclusiv cu inventar gol (P2); F03: competență opțională UNKNOWN distinctă de NOT_APPLICABLE (P2). M036-C04: dovezi de integritate și calificare completă. M-040 a recuperat raportul original M-036. M-038 a fost blocat de surse lipsă; M-039 a produs propuneri de documentație, nu acceptare.
M-042/M-043: remedierea RM-I3-R2; 28/28 PASS raportate de implementator. Candidat M-043: tree f65cbe26cb0a46c4c6f83d5b0ccde2fb236b25ab; arhivă declarată 65630 bytes; SHA-256 declarat e9d94d767d0474235b4dd7593ffc19bd9c3bb8049966ee77ae9f1dac8efde936. Preimagine M-035: tree 39b6e8af015e3f7ab578d287dfeb6cf7483abe3a.
NX-002 / SECURITY: CONDITIONAL GO static; 3/3 digesturi de surse/patch verificate independent de SECURITY, fără încălcări operaționale noi identificate static. M037-F01 (autenticitatea provenienței) și F02 (binding la politica aprobată) sunt DEFERRED TO I4, nu PASS. F03 remediată în sursă; F04 parțial închisă. ZIP original, checkout complet și calificare independentă runtime restante. Security Acceptance Gate PENDING.
M-044 ARHITECT_II: calificare independentă RM-I3-R2. Operatorul a confirmat că raportul a fost terminat în chatul Arhitect II, dar a șters M-044 din registrul NEXUS. Raportul integral nu a ajuns la Coordonator.
M-045 ARHITECT_II: recuperarea M-044, fără repetarea testelor. Stare UNCERTAIN în ultima captură (idle 300s, retransmiterea blocată). Nu șterge istoricul.
M-046 ARHITECT_II: ultimul mandat emis; recuperarea raportului final M-044 sau reutilizarea predării M-045, fără teste noi sau modificări repo. Dacă sursa lipsește, BLOCKED. Nu există confirmare de import, execuție sau raport final M-046 până la această predare.
Blocaj de transport NEXUS: raportul NUDGE-0d5b02d9b1ec4960be588e58440bd319 rămas în așteptare și taburi browser SLEEP/THROTTLED, observate în captura de la 19:36. Nu confunda acest incident cu un eșec al Routerului.

4. START HERE — ORDINEA RELUĂRII
A. Obține direct raportul integral M-044 din Arhitect II sau prin M-045/M-046. Nu mai genera mandate de recuperare identice înainte de verificarea conversației/registrului. Dacă transportul e blocat, transfer manual al raportului.
B. Evaluează verdictul real; nu presupune GO. Dacă rămân doar dovezi probatorii, pregătește calificarea locală focalizată pe arhiva exactă: SHA-256/manifest, reconstruire exactă, conservare B2 185/185 și 6/6 module acceptate, inventar T15, testele RM-I3 și controalele I3-R01–04. Reutilizează calificările acceptate; nu repeta campanii întregi fără motiv.
C. Închide obligațiile SECURITY aplicabile I3; păstrează F01/F02 pentru I4. Acceptă RM-I3 numai prin decizie explicită după dovezi suficiente. Abia apoi stabilește mandatul RM-I4 și condițiile de integrare, fără activarea Learning.

5. INVARIANTE ȘI PROTOCOL NEXUS
Learning OFF; Restricted; Free-only; B03 OFF PASS; B04 LIMITED ACCEPTANCE; EIG integral NOT ACCEPTED; OBSERVE/SHADOW/ACTIVE NO-GO; F3-01–12 conservate. Resource Manager estimează; Router recomandă; autoritatea existentă autorizează. Nicio extindere implicită a permisiunilor. Nu aproba commit/push/merge/release sau probe operaționale în afara mandatului.
La mesaje automate NEXUS răspunde cu JSON: {"missions":[{"id":"M-...","agent":"...","scope":"...","model":"...","reasoning":"...","prompt":"..."}],"status":"CONTINUE","roadmap_complete":false}. Numai missions conține mandate executabile; pending_missions este informativ. Dacă nu există sarcini noi, missions: [] cu motiv explicit WAITING/BLOCKED, fără ROADMAP_COMPLET nejustificat. Nu redistribui lucrări active, nu trata RESULT_READY ca ACCEPTED. În chat uman răspunde natural. Nu lista agenții STANDBY inutil.
NEXUS v0.10.1 și extensia 0.9.10 au primit actualizări raportate pentru captură, robustețea JSON, agent local High 50 pași, clipboard și continuitate. Calificarea live nu este completă; nu transforma predarea NAZERA într-o campanie de modificare NEXUS. Preferința operatorului: progrese reale, rapoarte scurte, documente lungi în TXT/MD, ZIP cu digest verificat când este posibil.

6. TRANSFER
Dacă este disponibil, atașează și dosarul extins anterior CONTINUITATE_COORDONATOR_2026-12-11.txt, contractele M-034/M-040, rapoartele M-043/NX-002/M-044 și arhivele candidate M-022/M-032/M-035/M-043. Nu presupune că fișierele din vechiul chat sunt automat accesibile. Identitățile istorice de mai sus sunt preluate din deciziile și rapoartele anterioare, nu reverificate pe Git sau PC în această predare. Nu s-au efectuat dezvoltare sau calificări noi.

Confirmă pe scurt rolul, starea, ultimul mandat, blocajele și artefactele lipsă. Nu executa sarcini noi până la mandat explicit; reia lucrările existente numai după verificarea precondițiilor și confirmarea operatorului. Nu repeta munca deja confirmată.
