# Runbook Codex pentru NAZERA

NAZERA este ecosistemul, iar NAZENT este agentul activ. Pentru validarea offline urmează [CONTRIBUTING.md](CONTRIBUTING.md). Pentru integrare și predare folosește secțiunea v0.12.1 de la final și [PROJECT_STATUS.md](PROJECT_STATUS.md). Exemplele v0.7–v0.10.0 sunt istorice. Pentru benchmarkuri curente folosește secțiunea v0.10.2 și confirmă autorizarea explicită a campaniei și a apelurilor de inferență. Terminalul implicit este CMD.

Context istoric v0.7.0 (nu aplica aceste instrucțiuni unei versiuni actuale): deschide directorul instalat v0.7.0. Nu modifica suita `engineering-advanced-1.0`, nu genera note fictive, nu activa billing și nu trimite cheile API către modele. Utilizează exact ID-urile de model autorizate din interfață, nu aliasuri sau presupuneri. Dacă ești Codex ca operator, nu include baremele în prompturile modelelor evaluate. Pentru evaluarea Codex ca subiect, execută testele din contexte noi; nu folosi conversația în care ai citit baremele.

1. Rulează `py -3 -m unittest discover -s tests -v` și verifică Docker în UI (diagnostic fără API). Verifică `ollama list` și cotele AI Studio. Asigură-te că versiunea v0.7 folosește cheia persistentă; nu afișa cheia.
2. Afișează suita (fără bareme): `py -3 intelligence_lab.py suite`. Înainte de orice consum, simulează comanda de mai jos fără `--execute`. Cere utilizatorului aprobarea bugetului efectiv, ținând cont de consumul anterior. Modele noi pot fi adăugate cu catalog/cote/allowlist.

```powershell
py -3 intelligence_lab.py run --provider gemini --model gemma-4-31b-it --tests E01 E02 E03 E04 E05 E06 E07 E08
```

3. După aprobare, execută aceeași comandă cu `--execute`. Maximum 8 cereri în acest exemplu. Nu relansa automat la eroare. Pentru modele cu cotă mică poți selecta o submulțime. Folosește `--pause 13` implicit sau mai mult conform cotei reale. Nu executa simultan instanțe cu același registru.

```powershell
py -3 intelligence_lab.py run --provider ollama --model qwen3:4b --tests E01 E02 E03 E04 E05 E06 E07 E08 --execute
```

4. Pentru GPT/Claude sau alt model extern, importă răspunsul separat (fără evaluare sau răspuns de referință atașat). Exemplu: `py -3 intelligence_lab.py import --model "Claude Sonnet exact-version" --test E02 --file answer.json`. Modelul manual primește aceeași suită. Parametrii și tokenurile necunoscute rămân necunoscute.
5. Exportă pachetul de evaluare anonimă: `py -3 intelligence_lab.py export --format blind --file blind-review.json`. Evaluatorul independent notează numai punctele manuale permise și justifică fiecare. Nu trimite pachetul către modelul pe care îl evaluezi. Introdu notele cu `py -3 intelligence_lab.py grade ID PUNCTE --notes "Justificare"` sau în UI. Nu evalua automat pe baza lungimii textului. Nu acorda scor unui rezultat cu eroare API sau laborator neexecutat.
6. Exportă `py -3 intelligence_lab.py export --format json --file benchmark-results.json` și `py -3 intelligence_lab.py export --format csv --file benchmark-results.csv`. Compară pe domeniu, disponibilitate, timp, consum și configurație; nu inventa metrici. Raportează rezultate incomplete ca atare. Recomandă roluri și fallback-uri, însă nu aplica profiluri fără aprobarea utilizatorului. În UI, Aprobă actualizează memoria și prioritatea routerului. `py -3 intelligence_lab.py status` permite inspectarea profilurilor și ID-urilor. Backup la directorul intelligence indicat în status.

Criteriu de finalizare: toate rezultatele disponibile sunt salvate, iar pentru cele indisponibile există explicație verificabilă. Nu confunda trecerea benchmarkului cu validarea unui proiect real de inginerie.

## v0.8 — inventarierea candidaților, fără campanie completă

Folosește directorul instalat v0.8.0. Utilizatorul introduce cheile în UI; nu solicita afișarea lor și nu citi/decripta secretele. Nu activa billing. Nu modifica suita existentă și nu lansa automat benchmarkurile înainte de autorizarea utilizatorului.

```powershell
py -3 external_providers.py status
py -3 external_providers.py discover --provider groq
py -3 external_providers.py discover --provider nvidia
py -3 external_providers.py discover --provider openrouter
py -3 external_providers.py discover --provider cohere
py -3 external_providers.py discover --provider cloudflare
```

Catalogurile pot fi sincronizate din UI; comenzile sunt opționale. Pentru planificarea unui test folosește ID-urile exacte autorizate (exemplu Groq):

```powershell
py -3 intelligence_lab.py run --provider groq --model openai/gpt-oss-120b --tests E01 E02 E03 E04 E05 E06 E07 E08
```

Fără `--execute` este dry-run. Nu lansa execuția completă înainte de suita finală de 12 teste. Noii furnizori sunt disponibili în benchmark, nu în routerul misiunilor încă. Cotele sunt locale, pe ferestre mobile; nu confunda disponibilitatea catalogului cu gratuitatea. Verifică disponibilitatea modelelor specializate separat și nu le evalua cu benchmarkul text dacă sunt incompatibile. Nu șterge rezultate istorice.

### v0.8.2 — persistență și catalog
Pentru v0.8.2, directorul implicit Windows era `%LOCALAPPDATA%\ResearchStudioAI\` (subdirectoare workspace, providers, intelligence); RSA_DATA explicit are prioritate pentru date. Nu modifica sau afișa secretele. Citește statusul și catalogul, filtrează modelele eligibile, cere confirmare înainte de autorizare, nu porni benchmark automat. Nu suprascrie datele vechi și nu combina automat bazele existente.

## v0.9.0 — campaign instructions (supersede earlier v0.7/v0.8 examples)

Work in the updated application directory. Preserve all Windows local app data. Do not read, print, extract or pass secrets to a model. Do not enable billing. Do not manually copy prompts to chat sites. Do not replace model endpoints within a benchmark. Keep the 12 frozen tests in `engineering-advanced-2.0` unchanged for comparisons. Old v1 results remain history only.

```powershell
py -3 -m unittest discover -s tests -v
py -3 capacity.py plan
```

Inspect each model's `limits`, `shared`, `usage`, `telemetry`, `max_calls_budget`, `planned` and `reason`. `provider_plan` already deducts shared quotas once; `group_summary` is an exclusive-use capacity estimate, not guaranteed separate upstream quota. Confirm account caps when unknown, especially NVIDIA and Cloudflare. Do not increase limits to force tests through. Report planned vs pending per provider and ask user approval before actual generation. Make sure Docker diagnostic works; missing Docker means E01 can be generated but remains unevaluated.

After explicit user authorization run a bounded batch:

```powershell
py -3 capacity.py run --execute --max-calls 20 --headroom 10
```

Only one runner at a time; don't run manual tests simultaneously. Resume with the same command after checking a new plan. Each exact endpoint remains an independent candidate even when its model family is shared with another provider. Never fill gaps with fabricated results. A failed API call is not a low intelligence score. Do not rerun repeatedly on 429/503. Keep the default reserve unless the user approves changes. Codex subscription itself is excluded from automatic quota forecasting; if requested, use individual `intelligence_lab.py run --provider codex --model default --tests E01 ... --execute` in a clean working directory. Do not let the evaluator see reference answers before responding as a test subject. Use blind export for independent grading. No automatic approval of roles before user review.

## v0.10.0 follow-up

Use the existing campaign protocol for Engineering Advanced 2.0; do not reset existing results or keys. `python capacity.py plan` is the dry-run capacity forecast. NVIDIA 100 RPD is migrated to unknown and a separate local safety budget (default 300 attempts/24h and 30 RPM) applies to text and specialists. Do not interpret that budget as NVIDIA's service entitlement or lift it without user approval. Register additional candidates in Laborator & memorie; do not authorize or call them without explicit free-tier confirmation. Specialist Smoke 1.0 is a separate synthetic test, not part of E01–E12. Local embedding model `embeddinggemma` is not a text benchmark candidate. Run offline tests before attempting real inference. Do not run full campaigns automatically.


## v0.10.2 — Benchmark Reliability

Suita curentă este engineering-advanced-2.1. Nu modifica enunțurile, cazurile sau baremele fără incrementarea versiunii suitei. Păstrează toate rezultatele anterioare; aprobările din 2.0 nu se transferă automat la 2.1. Nu trimite baremele, oracle-ul sau codul fixture-urilor către modelele evaluate.

În CMD, cu aplicația oprită și date temporare conform CONTRIBUTING.md:

    py -3 intelligence_lab.py suite
    py -3 capacity.py plan

Niciuna dintre comenzi nu trimite cereri de inferență. În plan verifică output_tokens_reserved, timeout_seconds, retry_exhausted, limitele și consumul fiecărei rute. Rezerva de 8192 pentru anumite rute nu crește limitele contului. Nu forța bugetul și nu activa facturarea.

Pentru test individual/suită, dry-run:

    py -3 intelligence_lab.py run --provider ollama --model qwen3:4b --tests E01 E10

Implicit se omit rezultatele livrate și probele blocate ale aceleiași configurații. --execute necesită autorizare explicită pentru consum. --repeat solicită retestare explicită, fără să șteargă încercările anterioare. Campania automată din capacity.py păstrează o singură încercare per endpoint/test/execuție și nu repetă nelimitat eșecurile. Replanifică înainte de reluare; nu rula simultan alte campanii.

Pentru E01/E10 cu outcome=needs_lab, folosește Reverifică în UI după diagnosticarea laboratorului. Același ID este actualizat fără inferență. Nu acorda scor unui rezultat trunchiat, fără text final, blocat sau invalid_format. Review-ul manual se face numai pe răspunsurile evaluate din suita curentă. Exporturile păstrează datele istorice și starea livrării.

Înaintea campaniei complete, rulează testele software, verifică Gitleaks și efectuează patru probe Docker deterministe (referințe și controale negative, fără inferență) cu `py -3 -B -X utf8 benchmark_selftest.py --execute`. Nu se scriu rezultate în baza de benchmarkuri de producție. Apoi cere aprobarea unui lot pilot mic, ținând cont de cotele reale. Nicio campanie live nu este autorizată implicit prin instalarea actualizării.


## v0.11.0 — Motor autonom

Cu serverul oprit, rulează `py -3 -B -X utf8 autonomous_selftest.py --execute`. Sunt 8 verificări deterministe, fără inferență. Demo offline în UI: 3 decizii, 2 instrumente, 0 apeluri AI, raport fără review. Pentru o misiune live cere autorizare explicită, configurează bugetele și permisiunile; nu porni automat un pilot. Nu trata o acțiune incertă ca nereușită sigur de repetat.

## v0.12.0 — Referință pentru validarea nativă (CMD)

Citește [PROJECT_STATUS.md](PROJECT_STATUS.md) și PR-ul activ. Oprește serverul cu Ctrl+C înainte de o probă nativă. Verifică copia de lucru și commitul pe care îl testezi.

```cmd
cd /d "%USERPROFILE%\Desktop\NAZERA"
git status --short --branch
git log -1 --oneline
```

Pentru o modificare care afectează simulatoarele, rulează testele izolate din [CONTRIBUTING.md](CONTRIBUTING.md), apoi:

```cmd
node --check static/ui.js
gitleaks git --redact .
py -3 -B -X utf8 engineering_selftest.py
```

Ultima comandă doar detectează. Pentru validarea nativă explicită, cu Docker Desktop Linux pornit și serverul oprit:

```cmd
py -3 -B -X utf8 engineering_selftest.py --execute --keep --agent
```

Pentru rerulare punctuală folosește `py -3 -B -X utf8 engineering_selftest.py --execute --keep --models first_order_decay diffusion_1d`. Cele opt probe au trecut în două rulări pe `e73ba6f` și `719b12c`, apoi împreună pe candidatul v0.12.1. Păstrează limitele și izolarea. Logurile și artefactele brute rămân local.

Pornește `START.bat`, verifică UI, catalogul și în alt CMD:

```cmd
curl http://127.0.0.1:8773/api/health
curl http://127.0.0.1:8773/api/storage
py -3 -B -X utf8 -c "import intelligence_lab as il; print('Historical results:',len(il.records())); print('Active suite:',il.VERSION)"
```

Compară versiunea afișată cu `identity.py`, verifică profilul selectat și suita activă, apoi confirmă păstrarea istoricului. În v0.12.1, profilul permanent conținea 24 de înregistrări ale suitei 2.0. Raportează rezultatele în [VALIDATION.md](VALIDATION.md) fără chei sau răspunsuri brute.

## Predare pentru v0.13.0

Nu începe prin a inventa un motor de învățare deja existent. Studiază jurnalul din autonomous_engine.py și indexul din semantic_memory.py; urmează propunerea din ROADMAP.md, proiectează schemele de persistență și criteriile de promovare a lecțiilor înainte de cod. Testează fără inferențe, apoi cere autorizare pentru comparația live memorie off/on.

## v0.12.1 — integrare și predare (CMD)

1. Verifică `git status --short --branch` și `git fetch origin`. Actualizează `main` prin `git pull --ff-only` dintr-o copie curată și lucrează pe o ramură dedicată.
2. Rulează `py -3 -B -X utf8 ci_check.py --docs-only` pentru schimbări de documentație. Pentru schimbări de cod rulează `py -3 -B -X utf8 ci_check.py` și verificările specifice componentelor afectate. Înainte de push, inspectează diff-ul și rulează `gitleaks git --staged --redact .` pe index, apoi scanează istoricul care urmează să fie publicat.
3. Deschide PR către `main`, verifică SHA-ul și starea `Quality gate` din workflow-ul NAZERA quality. Integrează PR-ul după trecerea verificărilor și confirmă rularea post-merge pe SHA-ul rezultat. Regula impune ramura la zi și se aplică administratorilor.
4. La acceptarea unei versiuni, verifică setările prin `gh api repos/IoanNatanael/nazera/branches/main/protection` sau REST autentificat. Pentru taguri compară tipul și ținta locală cu `git ls-remote --tags origin v0.12.0* v0.12.1*`. Sincronizează copia permanentă cu `origin/main`.
5. Predă commitul, PR-ul, dovezile și limitările. Include recomandarea pentru etapa următoare și criterii de acceptare măsurabile, conform [AGENTS.md](AGENTS.md).

Pentru laborator urmează [LAB_REPRODUCIBILITY.md](LAB_REPRODUCIBILITY.md). Pentru evaluarea blind urmează [BENCHMARKS.md](BENCHMARKS.md). Verificările de release sunt offline față de furnizorii AI.


## v0.12.4 corrective candidate — override historical release commands

Use only [isolated local qualification](docs/hardening-local-qualification.md) for this candidate after explicit Project Control authorization. Do not pull main, run the historic full solver/Docker campaign, access persistent data, repair profiles, merge or release. Worker 1 and Worker 2 are validation-only; no implementation delegation. Existing Worker 2 qualification harness is preserved separately.


## Corrective implementation handoff — 2026-12-05

Code target `97103b5702f2203b635df2f0ce51d20e40705be1` — [CI PR 47448701713](https://github.com/IoanNatanael/nazera/actions/runs/47448701713); All five PR jobs verified PASS on this exact code SHA. The documentation-only descendant is not a new code target.

The prior code checkpoint `7239aaae0ba464f5cb0f057711d33bc35e410825` passed both push/PR CI (47447894090, 47447900047); 292 tests on both Windows configurations, 287 passed + 5 skipped on Ubuntu, autonomous selftest 8/8. Corrective commits after the original audit: 69dc0c2, 945aedb, cdf9771, ee3e502, 63d7eb4, a2ef60b, 1f827da, a85b496, c34df27, 7239aaa, b7874a8 and 97103b5. Intermediate CI failures were conservatively retained, including the old lab fixture expecting paths instead of bytes and the old over-limit log fixture expecting a truncated file instead of withholding. No force push.

See the [AUD-I-01–10 and ST-01–44 matrix](docs/infrastructure-compliance-v0.12.4.md) and [isolated CMD runbook](docs/hardening-local-qualification.md). NO-GO for merge, release, integral runtime qualification and Learning integration. Restricted re-audit only. Python Lab production, OpenFOAM, POSIX native, Codex/Claude CLI, opaque binary exports and lesson promotion remain blocked. Core Iteration 3 remains separate. No personal profile or actual inference accessed.
