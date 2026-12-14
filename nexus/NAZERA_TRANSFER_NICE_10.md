# NAZERA — Transfer de experiență din NEXUS / NICE 1.0

## Decizie de proiect

NICE se încheie la 1.0. NEXUS rămâne un mediu preliminar de utilizare și observație practică. NAZERA este proiectul separat în care se vor folosi lecțiile rezultate din experiența reală. Acest document nu autorizează modificări în repository-ul NAZERA și nu introduce un roadmap NICE 1.1–2.0.

## Ce există și ce nu este demonstrat încă

| Domeniu | Implementare NEXUS | Nivel de dovadă actual |
|---|---|---|
| Chat local, răspuns unic, context | NICE 0.1–0.3 | Regresii offline și inferențe simulate; Windows/Ollama real necalificate |
| Calcule și verificare HIGH | NICE 0.2/0.6 | Aritmetică deterministă verificată pe cazuri sintetice; efectul asupra modelului real nemăsurat |
| Memorie explicită | NICE 0.3 | Persistență și separare verificate offline; utilitate reală nemăsurată |
| Propuneri, aprobare, backup, restaurare | NICE 0.4/0.7 | Teste sintetice; nu un sandbox OS și nu o tranzacție multi-fișier atomică garantată |
| Documente, inventar | NICE 0.5 | Teste de parsare/extragere; nu OCR sau interpretare integrală a oricărui document |
| Planificare și dependențe | NICE 0.8 | Verificare deterministă a structurii; planurile nu execută sarcini |
| Desktop | NICE 0.9 | Capturi selectate, interpretare consultativă; niciun control automat mouse/tastatură |
| Calificare | NICE 1.0 | 272 teste selectate: 252 PASS, 20 SKIP, 0 FAIL/ERROR; comparația live este disponibilă, dar neexecutată în mediul de build |
| Autonomie nesupravegheată | Nu este calificată | Nu se acceptă pe baza testelor offline |

## Lecții inginerești transferabile (propuneri, nu decizii NAZERA aprobate)

1. Separă competența modelului de autoritatea de execuție. Un verdict AI pozitiv nu reprezintă o permisiune.
2. Folosește verificatoare deterministe pentru cerințe verificabile; păstrează verificarea semantică distinctă.
3. Nu confunda starea declarată cu starea confirmată. Identitatea misiunii, fișierului, rezultatului și încercării trebuie să rămână distincte.
4. Aprobarea trebuie să privească ținta, diferențele și versiunea exactă; stale approvals trebuie respinse. Backup și restaurare nu sunt echivalente cu atomicitatea completă.
5. Păstrează evidențele, limitele și rezultatele neconfirmate. Nu folosi un scor sintetic drept certificat de siguranță.
6. Fă o distincție explicită între testarea logicii software, modelul real, platforma reală, costul operațional și validarea utilizatorului.
7. Pentru resurse limitate, compară rutele și modelele secvențial, pe același set de cazuri, cu scoruri și costuri separate. Efectul verificării HIGH trebuie demonstrat, nu presupus.
8. Păstrează UI compact și contextual: rezultatul, starea, aprobarea și următorul pas trebuie să fie clare, fără să ascunzi incertitudinea.

Aceste principii rezultă din arhitectura și riscurile discutate în evoluția NICE. Ele sunt o bază de evaluare pentru NAZERA, nu dovada că toate sunt deja îndeplinite acolo.

## Campanie practică recomandată

- Q1: conversații, corectarea contextului, calcule și întrebări cu informații insuficiente.
- Q2: documente sintetice, capturi fără date sensibile, comparație vizuală înainte/după.
- Q3: proiect de test separat, planificare, propuneri de maximum patru fișiere text, verificarea diferențelor, aprobarea explicită, restaurare.
- Q4: compararea modelului direct cu NICE HIGH, pe fiecare model local instalat; smoke înainte de standard. Păstrează seed, digest model și raport JSON.
- Q5: observații de fiabilitate la utilizare supravegheată. Nu autoriza funcționarea nesupravegheată și nu considera Codex/Autopilot drept acoperite de protecția chatului NICE.

Acestea sunt scenarii de utilizare/calificare, nu misiuni automate. Înainte de a lucra asupra fișierelor reale, validează pe copii, cu backup independent. Dacă o observație sau un rezultat nu poate fi confirmat, marchează-l explicit astfel.

## Jurnal practic — șablon de completat după fiecare incident relevant

```text
ID observație:
Data și versiunea NEXUS:
Model / digest / nivel reasoning:
Scenariu / cerință exactă (fără date sensibile):
Rezultat așteptat și criterii:
Rezultat observat:
Dovezi (raport, diferențe, hashuri, log):
Timp / tokeni / resurse măsurate (sau necunoscut):
A necesitat intervenție umană? De ce?
A fost afectat un fișier? Care era ținta autorizată?
Backup / restaurare / rezultat verificat:
Clasificare: SUCCES | EROARE | INCERT | NEVALIDAT
Cauză confirmată sau ipoteză:
Ce ar trebui păstrat / schimbat în NAZERA:
```

## Condiții pentru transferul unei concluzii către NAZERA

Include scenariul real, dovada, limita concluziei, reproductibilitatea și costul. Nu transfera automat codul experimental sau configurațiile cu permisiuni largi. Păstrează testele publice NICE drept regresii de referință, iar pentru evaluări mai importante construiește separat seturi noi, inclusiv cazuri ținute în afara dezvoltării. Nu declara creșteri de inteligență fără scoruri empirice comparabile.

Nicio experiență live pe laptopul operatorului nu a fost inventată pentru acest dosar. Starea actuală este calificare operațională parțială; completarea jurnalului se face în timpul utilizării reale.
