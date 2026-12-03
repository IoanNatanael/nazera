# Reguli de lucru pentru NAZERA

## Context și predare

- Începe cu [PROJECT_STATUS.md](PROJECT_STATUS.md), [ARCHITECTURE.md](ARCHITECTURE.md), [ROADMAP.md](ROADMAP.md), [VALIDATION.md](VALIDATION.md) și [KNOWN_ISSUES.md](KNOWN_ISSUES.md). Verifică HEAD, PR-ul activ și modificările locale.
- Terminalul implicit al utilizatorului este CMD pe Windows. Folosește sintaxa CMD (`%USERPROFILE%`, `cd /d`); marchează explicit orice excepție PowerShell.
- La fiecare etapă actualizează statusul, changelogul, dovezile de test și limitările relevante. Nu marca un test drept trecut înainte de rezultat; nu confunda un plan sau o probă simulată cu o validare reală.
- Încheie fiecare iterație cu o recomandare pentru etapa următoare și criterii concrete de acceptare. Include baza Git, commitul rezultat, verificările efectuate și limitările rămase.

## Roluri în colaborare

- **ChatGPT** pregătește arhitectura, cercetarea, specificațiile, strategia și auditul.
- **Codex** implementează, testează local, depanează, operează Git și integrează PR-urile după trecerea verificărilor.
- **Utilizatorul** ia deciziile strategice și aprobă direcția proiectului.
- **Alți agenți AI** pot furniza o evaluare independentă când este necesară, pe baza materialelor autorizate.

## Cod și date

- Directorul permanent al aplicației este `%USERPROFILE%\Desktop\NAZERA`. Folosește `identity.py` ca sursă pentru numele ecosistemului NAZERA, agentul NAZENT, versiunea afișată și identificatorii aplicației.
- Profilul Windows și registrul simulatoarelor sunt locale, în `%LOCALAPPDATA%\NAZERA`. Instalațiile cu profil nemigrat folosesc `%LOCALAPPDATA%\ResearchStudioAI`. Respectă `RSA_DATA` (profil complet izolat, inclusiv credențialele Gemini pe Windows) și verifică profilul efectiv înainte de o modificare de stocare. Alegerea profilului este fixată la începutul sesiunii; nu o schimba dinamic. Nu reconstitui marcajul de migrare fără verificarea datelor curente și a backupurilor.
- În Git intră codul, documentația și exemplele sintetice necesare testelor. Păstrează cheile, credențialele, bazele de date, datele personale, misiunile și rezultatele brute ale benchmarkurilor exclusiv local. Aceeași regulă se aplică folderului `tools/`, modelelor Ollama și imaginilor Docker.
- Folosește date sintetice în teste și în materialele trimise agenților sau furnizorilor. Exclude valorile secrete din loguri, prompturi, diff-uri, commituri, rapoarte, issue-uri și PR-uri.

## Dezvoltare și integrare

- Folosește `main` pentru versiunile stabile și câte o ramură de lucru pentru fiecare funcționalitate sau corecție. Consultă [fluxul de colaborare](CONTRIBUTING.md) pentru predarea sarcinilor între agenți.
- Verifică starea Git și instrucțiunile din proiect înainte de editare. Păstrează modificările existente. Cere autorizare înainte de ștergeri distructive, rescrierea istoricului sau înlocuirea datelor utilizatorului.
- Adaugă explicit fișierele intenționate. Inspectează diff-ul și fișierele din index înainte de commit. Scanează fișierele și commiturile care urmează să fie publicate. Un fișier deja urmărit necesită o remediere în Git dacă a fost adăugat din greșeală.
- Verifică destinația publică `IoanNatanael/nazera` înainte de publicare. Rulează Gitleaks pe index și pe istoricul care urmează să fie publicat. Folosește un PR către `main` și păstrează istoricul Git fără force push.
- Integrează toate modificările prin PR-uri la zi cu `main`, după `Quality gate` de la GitHub Actions. Regula se aplică și administratorilor, fără aprobări obligatorii sau Code Owner. Verifică regula prin API la predarea unei versiuni.
- Leagă tagurile de versiunea din `identity.py` și de commitul verificat de pe `main`. Publică tagul de versiune după validarea finală.

## Testare și rulare

- Rulează întâi testele offline în date temporare, conform [documentației de colaborare](CONTRIBUTING.md). Verifică sintaxa JavaScript când modifici interfața. Verifică separat integrarea reală când face parte din sarcină.
- Folosește laboratorul containerizat pentru codul generat de modele. Menține izolarea, protecția intrărilor și verificarea artefactelor. Schimbările Docker și rulările care consumă cote se fac în mandatul explicit al sarcinii.
- Păstrează suita și rezultatele existente. Pentru benchmarkuri AI consultă [CODEX_RUNBOOK.md](CODEX_RUNBOOK.md) și confirmă autorizarea, furnizorii și bugetul înainte de apeluri.
- Consultă `engineering-tools.json` din profilul activ pentru executabile, comenzi și probe inginerești. Actualizează starea unei probe după rularea efectivă. Păstrează locațiile FreeCAD și OpenModelica instalate de sistem când muți folderul portabil.


## Frontiera simulatoarelor native

În v0.12.0, `simulate` acceptă exclusiv șabloane numerice validate și surse controlate de aplicație. Nu adăuga opțiuni pentru comenzi shell arbitrare, macro-uri AI pe gazdă sau căi de intrare arbitrare. Codul generat de modele rămâne în Python Lab. Păstrează Docker fără rețea, fără pull și cu imaginea locală fixată; verifică rezultatele prin referințe analitice și nu transforma diagnosticele eșuate în dovezi. Testează cu date sintetice și fără inferență. Probele native trebuie executate pe calculatorul țintă înainte de declararea compatibilității.


## Public quality infrastructure

Respectă SECURITY.md, BENCHMARKS.md și LAB_REPRODUCIBILITY.md. Nu include secrete sau fixture-uri blind în Git. Suita publică nu este evaluare blind. CI rulează offline, fără chei și cu permisiuni read-only. Nu activa pull_request_target sau runner personal pentru cod neîncrezut. Păstrează imaginea validată; buildurile candidate sunt explicite. Actualizează statusul și rezultatele numai după verificare. Protecțiile GitHub se configurează separat de workflow.
