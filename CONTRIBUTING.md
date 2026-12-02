# Colaborare la NaZnAI

`main` este ramura stabilă. Repository-ul privat `NaZnAI` distribuie codul și documentația. Directorul local de date și instalările instrumentelor aparțin fiecărui calculator. Citește [AGENTS.md](AGENTS.md) înainte de orice modificare.

## Ramuri și versiuni

În directorul permanent, verifică modificările locale înainte de actualizare. După conectarea repository-ului privat, folosește un pull fast-forward pe `main`. Dacă există modificări sau ramuri divergente, păstrează-le și examinează diferențele înainte de integrare.

```powershell
git status --short --branch
git switch main
git pull --ff-only
git switch -c feature/nume-scurt
```

Editează pe ramura de lucru și adaugă fiecare fișier intenționat cu `git add -- <fișier>`. Revizuiește `git diff --cached` și scanează conținutul înainte de publicare. Integrează pe `main` după testare și revizuire, de preferat printr-un pull request. Folosește un tag adnotat `vX.Y.Z` pe commitul care conține versiunea respectivă în `app.py`.

## Predarea între ChatGPT, Codex și alți agenți

- Persoana sau agentul care începe sarcina notează obiectivul, criteriile de acceptare, ramura și SHA-ul commitului de bază. Poate furniza și un issue sau un PR accesibil colaboratorilor autorizați.
- Agentul care editează deschide copia de lucru pentru ramura aleasă, citește instrucțiunile proiectului și verifică diferențele înainte de editare. Pentru lucru simultan, folosește ramuri și worktree-uri distincte.
- La predare, include ramura, SHA-ul rezultat, fișierele schimbate, comenzile de verificare și ce a trecut. Menționează explicit verificările care mai depind de o instalare locală, de rețea sau de cote.
- Când un agent are doar acces conversațional, oferă-i fișiere sau fragmente revizuite și baza Git corespunzătoare. Aplică propunerile în copia de lucru și verifică diff-ul rezultat.
- Trimite cod și date sintetice. Păstrează datele contului, căile specifice calculatorului, cheile, misiunile și exporturile brute în stocarea locală.

## Teste offline pe Windows

Comanda folosește un director temporar pentru datele aplicației și pentru testele stocării de credențiale.

```powershell
@'
import os
import subprocess
import sys
import tempfile

with tempfile.TemporaryDirectory(prefix='naznai-tests-') as tmp:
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

## Instrumente inginerești pe fiecare calculator

Păstrează căile absolute și versiunile efective în `%LOCALAPPDATA%\ResearchStudioAI\engineering-tools.json`. Registrul local indică executabilul sau imaginea, comanda programatică, formatele, resursele necesare, starea și rezultatul probei minime. Directorul indicat de registru păstrează intrările și ieșirile sintetice ale verificării.

În documentația și testele din repository folosește comenzi parametrizate și fișiere sintetice. Binarul simulatorului, datele de execuție și imaginea Docker se gestionează la nivelul calculatorului care le folosește.
