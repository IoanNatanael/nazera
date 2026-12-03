# Colaborare la NAZERA

`main` este ramura stabilă. Repository-ul public `IoanNatanael/nazera` distribuie codul și documentația. Directorul local de date și instalările instrumentelor aparțin fiecărui calculator. Citește [AGENTS.md](AGENTS.md) înainte de orice modificare.

## Ramuri și versiuni

În directorul permanent, verifică modificările locale înainte de actualizare. După conectarea repository-ului public, folosește un pull fast-forward pe `main`. Dacă există modificări sau ramuri divergente, păstrează-le și examinează diferențele înainte de integrare.

```powershell
git status --short --branch
git switch main
git pull --ff-only
git switch -c feature/nume-scurt
```

Editează pe ramura de lucru și adaugă fiecare fișier intenționat cu `git add -- <fișier>`. Revizuiește `git diff --cached` și scanează conținutul înainte de publicare. Integrează pe `main` printr-un pull request după trecerea verificărilor. Folosește un tag adnotat `vX.Y.Z` pe commitul care conține versiunea respectivă în `identity.py`, după validarea finală.

## Predarea între ChatGPT, Codex și alți agenți

Responsabilitățile și criteriile minime de predare sunt în [AGENTS.md](AGENTS.md#roluri-în-colaborare).

- Persoana sau agentul care începe sarcina notează obiectivul, criteriile de acceptare, ramura și SHA-ul commitului de bază. Poate furniza și un issue sau un PR accesibil colaboratorilor autorizați.
- Agentul care editează deschide copia de lucru pentru ramura aleasă, citește instrucțiunile proiectului și verifică diferențele înainte de editare. Pentru lucru simultan, folosește ramuri și worktree-uri distincte.
- La predare, include ramura, SHA-ul rezultat, fișierele schimbate, comenzile de verificare și ce a trecut. Menționează explicit verificările care mai depind de o instalare locală, de rețea sau de cote.
- Când un agent are doar acces conversațional, oferă-i fișiere sau fragmente revizuite și baza Git corespunzătoare. Aplică propunerile în copia de lucru și verifică diff-ul rezultat.
- Trimite cod și date sintetice. Păstrează datele contului, căile specifice calculatorului, cheile, misiunile și exporturile brute în stocarea locală.

## Teste offline pe Windows (CMD implicit)

Comandă recomandată în Command Prompt, din directorul proiectului:

```cmd
py -3 -B -X utf8 -c "import os,subprocess,sys,tempfile; t=tempfile.TemporaryDirectory(); env=dict(os.environ,RSA_DATA=os.path.join(t.name,'data'),LOCALAPPDATA=t.name,GEMINI_API_KEY=''); r=subprocess.run([sys.executable,'-B','-X','utf8','-m','unittest','discover','-s','tests','-q'],env=env); t.cleanup(); sys.exit(r.returncode)"
```

Varianta PowerShell de mai jos este alternativă, nu terminalul implicit.

Comanda folosește un director temporar pentru datele aplicației și pentru testele stocării de credențiale.

```powershell
@'
import os
import subprocess
import sys
import tempfile

with tempfile.TemporaryDirectory(prefix='nazera-tests-') as tmp:
    env = dict(os.environ, RSA_DATA=os.path.join(tmp, 'data'),
               LOCALAPPDATA=tmp, GEMINI_API_KEY='')
    result = subprocess.run(
        [sys.executable, '-B', '-X', 'utf8', '-m',
         'unittest', 'discover', '-s', 'tests', '-q'],
        env=env,
    )
    sys.exit(result.returncode)
'@ | py -3 -X utf8 -
```

Pentru interfața web rulează `node --check static/ui.js`. [CODEX_RUNBOOK.md](CODEX_RUNBOOK.md) descrie separat benchmarkurile AI și bugetele lor.


## Migrarea profilului Windows

1. Oprește toate instanțele aplicației. Verifică existența profilului actual, a directoarelor cu misiuni și artefacte și orice valoare `RSA_DATA`. Începând cu această revizie v0.10.1, `RSA_DATA` selectează un profil complet izolat, inclusiv configurația Gemini protejată DPAPI pe Windows. Workspace-ul este chiar directorul indicat de `RSA_DATA`, nu un subdirector. Alegerea se fixează pentru întreaga sesiune. Nu seta `RSA_DATA` pentru profilul normal migrat; un override existent nu primește automat credențialele Gemini din profilul implicit anterior.
2. Fă backup local separat pentru checkout și pentru profil. Compară inventarul și hashurile SHA-256 ale copiilor cu sursele și rulează `PRAGMA integrity_check` pe bazele SQLite din backup. Păstrează fișierele în același cont utilizator Windows pentru decriptare.
3. Copiază profilul verificat la `%LOCALAPPDATA%\NAZERA`, păstrând structura și toate fișierele. Actualizează în registrul local numai căile instrumentelor portabile și ale dovezilor copiate. FreeCAD și OpenModelica rămân la locațiile lor de instalare.
4. Adaugă în noul profil `.migration-complete.json` numai după validarea copiei, cu `schema` egal cu `1` și lista `databases` a bazelor prezente dintre `workspace/studio.sqlite`, `workspace/quota.sqlite`, `providers/providers.sqlite`, `intelligence/benchmarks.sqlite` și `semantic/memory.sqlite`. Dacă marcajul lipsește și ambele profiluri conțin date, pornirea se oprește. Dacă numai unul conține date, acesta poate fi selectat. Bazele active declarate în marcaj sau găsite în profiluri sunt verificate prin existență, tabelul așteptat și `PRAGMA quick_check(1)`; o bază lipsă, goală, invalidă sau inaccesibilă oprește pornirea. Cele cinci căi sunt bazele active ale aplicației; copiile istorice se păstrează în backupuri, nu se declară drept baze active.
5. După pornire, verifică starea credențialelor fără inferență, cotele, memoria, benchmarkurile existente și accesul la artefacte. Păstrează sursa și backupul pentru revenire. La revenire, oprește aplicația curentă și salvează întâi datele noi. Cele două profiluri nu se sincronizează.

## Recuperarea profilului

Un mesaj de profil ambiguu sau incomplet este o protecție împotriva folosirii unor date învechite. Nu recrea automat marcajul și nu porni versiunea veche pentru a ocoli eroarea.

1. Oprește toate instanțele NAZERA și Research Studio AI, inclusiv procesele de lucru. Verifică dacă există un override `RSA_DATA`. Nu modifica bazele în timp ce alte procese le folosesc.
2. Salvează separat copii complete ale ambelor profiluri și, dacă este cazul, ale directorului indicat de override. Include artefactele, credențialele criptate, fișierele SQLite și eventualele fișiere WAL/journal. Compară inventarul și hashurile SHA-256; rulează `PRAGMA integrity_check` pe copii. Nu încărca aceste backupuri în Git.
3. Identifică profilul care conține cele mai recente date folosind manifestul migrării, misiunile, rezultatele benchmarkurilor, cotele și artefactele. Nu alege numai după numele directorului sau data unui singur fișier. Dacă nu poți determina profilul autoritativ, oprește recuperarea și cere verificare manuală.
4. Dacă profilul NAZERA este autoritativ, restaurează componentele lipsă exclusiv dintr-o copie verificată a acestuia, preferabil ulterioară migrării. Verifică cele cinci baze active și credențialele DPAPI pe același cont Windows. Creează din nou `.migration-complete.json` numai după validarea inventarului complet și a tuturor bazelor necesare; folosește schema 1 și căile active din secțiunea Migrarea profilului Windows. Păstrează profilul vechi și copiile de siguranță.
5. Pornește o singură instanță. Confirmă că workspace-ul, furnizorii, Intelligence Lab și memoria indică profilul ales. Verifică misiunile, cotele, credențialele și artefactele fără apeluri de inferență. Nu șterge backupurile până la validarea completă.

### Revenire la v0.10.0

Revenirea codului nu înseamnă revenirea datelor. v0.10.0 folosește implicit `%LOCALAPPDATA%\ResearchStudioAI`. Dacă este necesară revenirea, oprește toate instanțele și fă mai întâi o copie verificată a profilului NAZERA actual, inclusiv datele acumulate după migrare. Verifică compatibilitatea formatului cu versiunea țintă. Arhivează separat vechiul profil, apoi pregătește o copie completă a profilului autoritativ în locația cerută de versiunea țintă; nu suprascrie în loc fișiere active și nu amesteca manual baze sau cote. Păstrează toate sursele și backupurile intacte. Înainte de întoarcerea la NAZERA, migrează din nou profilul care a fost efectiv utilizat după rollback; nu reutiliza automat un marcaj mai vechi. Dacă întregul profil nou a dispărut, identifică și recuperează ultima copie verificată înainte de pornire, deoarece un profil vechi rămas singur nu dovedește că este cel mai recent.

## Instrumente inginerești pe fiecare calculator

Păstrează căile absolute și versiunile efective în `engineering-tools.json` din profilul Windows activ. Pentru un profil migrat, acesta este `%LOCALAPPDATA%\NAZERA\engineering-tools.json`. Registrul local indică executabilul sau imaginea, comanda programatică, formatele, resursele necesare, starea și rezultatul probei minime. Directorul indicat de registru păstrează intrările și ieșirile sintetice ale verificării.

În documentația și testele din repository folosește comenzi parametrizate și fișiere sintetice. Binarul simulatorului, datele de execuție și imaginea Docker se gestionează la nivelul calculatorului care le folosește.


## Motor autonom (v0.11.0)

`studio.sqlite` conține și checkpointurile/jurnalul NAZENT. Backupul permanent trebuie să includă întregul workspace, inclusiv `autonomous/`. Nu copia baza SQLite în timp ce rulează serverul sau alte procese. Nu reinițializa bugetele sau acțiunile incerte după un restart. Oprirea aplicației în timpul unei acțiuni poate lăsa efecte externe nereconciliate; verifică manual cotele, artefactele și starea înainte de reluare. În această versiune, reluarea nu reexecută aceeași acțiune incertă; nu încerca să ocolești protecția reformulând cererea.

Testele offline rulează cu profil temporar și folosesc răspunsuri simulate. În CMD: `py -3 -B -X utf8 autonomous_selftest.py --execute`. Pentru validarea UI folosește mai întâi Demo offline. Nicio probă live fără consimțământ și buget explicit. Pentru revenire la v0.10.2, oprește serverul, păstrează backupul complet al profilului și nu șterge tabelele agent_missions/agent_events; versiunea clasică nu le citește.


## Execuție inginerească (v0.12.0)

`engineering_runtime.py`, `engineering_specs.py`, `engineering_models.py` și `engineering_execution.py` formează frontiera dintre directorul AI și simulatoarele locale. Niciun text de model, cale sau comandă arbitrară nu ajunge în scripturile native. Nu relaxa intervalele/șabloanele sau protecțiile Docker pentru a trece o probă. Actualizează versiunea șabloanelor când modifici contractele ori referințele numerice.

Validează întâi suita Python offline, apoi rulează cu serverul oprit `py -3 -B -X utf8 engineering_selftest.py --execute --keep --agent`. Rezultatele native sunt date locale, nu se comit. `--models` permite rerularea strictă a probelor nereușite. Un executabil detectat nu reprezintă un solver verificat. La timeout sau restart, inspectează procesele/containerele și logurile înaintea reluării; nu reexecuta identic acțiuni incerte. `engineering-tools.json` rămâne registrul instalărilor și probelor locale, separat de catalogul dinamic al adaptoarelor. Nu instala biblioteci sau imagini automat și nu trimite chei sau date locale către simulatoare ori modele.


## Documentație la predare

Actualizează PROJECT_STATUS.md, VALIDATION.md, CHANGELOG.md și KNOWN_ISSUES.md în funcție de schimbări. Actualizează ARCHITECTURE.md când se schimbă contractele sau persistența; ROADMAP.md și VISION.md numai când se schimbă direcția. Rezultatele brute rămân locale. Include SHA-ul verificat, comenzile și blocajele în PR. Nu trece statusul la validat înaintea dovezilor.

## CI și merge gate

Rulează `py -3 -B -X utf8 ci_check.py` pentru testele izolate și selftest offline, `py -3 -B -X utf8 ci_check.py --docs-only` pentru documentație și `node --check static/ui.js` când modifici JavaScript. GitHub Actions verifică Linux Python 3.12, Windows Python 3.12/3.14, Gitleaks și `Quality gate`. Protecția main cere un PR la zi și `Quality gate` de la GitHub Actions, inclusiv pentru administratori. Force push și ștergerea ramurii sunt blocate. Probele native și UI/profil rămân locale. Vezi [CODEX_RUNBOOK.md](CODEX_RUNBOOK.md) pentru verificările înainte de integrare.
