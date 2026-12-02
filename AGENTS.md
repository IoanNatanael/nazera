# Reguli de lucru pentru NaZnAI

## Cod și date

- Directorul permanent al aplicației este `%USERPROFILE%\Desktop\NaZnAI`. Versiunea reală este declarată în `app.py`.
- Datele aplicației și căile simulatoarelor sunt locale, în `%LOCALAPPDATA%\ResearchStudioAI`. Respectă și o valoare explicită `RSA_DATA` pentru instanța la care lucrezi.
- În Git intră codul, documentația și exemplele sintetice necesare testelor. Păstrează cheile, credențialele, bazele de date, datele personale, misiunile și rezultatele brute ale benchmarkurilor exclusiv local. Aceeași regulă se aplică folderului `tools/`, modelelor Ollama și imaginilor Docker.
- Folosește date sintetice în teste și în materialele trimise agenților sau furnizorilor. Exclude valorile secrete din loguri, prompturi, diff-uri, commituri, rapoarte, issue-uri și PR-uri.

## Dezvoltare și integrare

- Folosește `main` pentru versiunile stabile și câte o ramură de lucru pentru fiecare funcționalitate sau corecție. Consultă [fluxul de colaborare](CONTRIBUTING.md) pentru predarea sarcinilor între agenți.
- Verifică starea Git și instrucțiunile din proiect înainte de editare. Păstrează modificările existente. Cere autorizare înainte de ștergeri distructive, rescrierea istoricului sau înlocuirea datelor utilizatorului.
- Adaugă explicit fișierele intenționate. Inspectează diff-ul și fișierele din index înainte de commit. Scanează fișierele și commiturile care urmează să fie publicate. Un fișier deja urmărit necesită o remediere în Git dacă a fost adăugat din greșeală.
- Verifică destinația privată `NaZnAI` înainte de publicare. Pentru primul push, prezintă lista, rezultatul scanării și dimensiunea repository-ului și așteaptă aprobarea utilizatorului.
- Leagă tagurile de versiunea declarată în aplicație și de commitul verificat de pe `main`.

## Testare și rulare

- Rulează întâi testele offline în date temporare, conform [documentației de colaborare](CONTRIBUTING.md). Verifică sintaxa JavaScript când modifici interfața. Verifică separat integrarea reală când face parte din sarcină.
- Folosește laboratorul containerizat pentru codul generat de modele. Menține izolarea, protecția intrărilor și verificarea artefactelor. Schimbările Docker și rulările care consumă cote se fac în mandatul explicit al sarcinii.
- Păstrează suita și rezultatele existente. Pentru benchmarkuri AI consultă [CODEX_RUNBOOK.md](CODEX_RUNBOOK.md) și confirmă autorizarea, furnizorii și bugetul înainte de apeluri.
- Consultă `%LOCALAPPDATA%\ResearchStudioAI\engineering-tools.json` pentru executabile, comenzi și probe inginerești. Actualizează starea unei probe după rularea efectivă.
