# NZ698 — Regresii Node offline, fără blocare nelimitată

Bază exactă: `559ca0167790ba94305cab4e9b4543b35d1320f7`, tree
`fa0c59d95271b2bf790ba38aa488ec9c0146bb96` (900 fișiere Git). Nu se
modifică `static/ui.js`, app, startup, native, furnizorii sau protecțiile.

## Defecte reale și corecții minimale

1. `test_operator_pairing_ui.js`: actuala tăiere a sursei de la comentariul
   pairing până la EOF includea acum controlere private și eșua cu
   `ReferenceError: selectedOfflinePresented is not defined`.
   Delimitare exactă a handlerelor actuale + stare fixture ordinary, fără
   execuția prezentărilor private. Toate aserțiunile inițiale sunt păstrate.
2. `test_hardening_integration_ui.js`: același setup vechi și extractor
   de pollere anterior gardului pentru fixture privat. Reutilizează setup
   reparat și cele două expresii actuale complete, inclusiv gardul.
3. `test_stop_status_ui.js`: extractorul single-line pentru `api` nu mai
   era valid (funcția este multiline). Se execută funcția reală completă
   și helper-ele reale de sesiune/STOP; starea fixture ordinary și apelul
   inițial explicit după pairing înlocuiesc inițializarea istorică implicită.
   Aserțiunile inițiale pentru toate cele patru moduri rămân.
4. `test_operator_import_rehearsal_ui.cjs`: `fs.readFileSync(0)` rămânea
   blocat dacă producătorul nu închidea pipe-ul; reprodus cu pipe gol lăsat
   deschis, terminat extern după 3,0 s. Citirea anonimă actuală este acum
   limitată la 2 MiB / 5 s; lipsă, malformed/oversize și timeout → exit 1
   `HOLD_CAPTURE_INPUT` fără ecou de bearer sau date. Pipeline real
   Alpha/Beta/partial și aserțiunile existente rămân.

După fix, pipe gol deschis a ieșit controlat la 5,081 s, iar EOF gol,
JSON malformed cu marker sintetic și >2 MiB au fost refuzate în <0,06 s,
cu mesaj fix și fără stdout. Nu pretindem că acesta a fost cauza certă
a vechii campanii generale fără transcript.

## Cum se rulează

CI-ul oficial existent execută `node --check static/ui.js` pentru sintaxă,
nu promite o campanie Node de browser sau de fixture. Testele VM istorice
au invocare directă, read-only, scope de fișiere și timeout exterior.
Exemplu Linux pentru un test independent:

```sh
timeout -k 2 35 node --permission --allow-fs-read="$PWD/tests/test_project_mission_handoff_ui.cjs" --allow-fs-read="$PWD/static" tests/test_project_mission_handoff_ui.cjs </dev/null
```

Campania efectivă a folosit suplimentar un namespace de rețea neprivilegiat
tranzitoriu fără egress extern, HOME/TMPDIR private, env curățat, Node
24.24.0 și umask 077. Testele generatoare controlate au acces la propriile
comenzi Python offline, iar testele artefactelor la propriile exemple;
nu se permite pornirea app. Pentru `test_hardening_integration_ui.js`,
adaugă read-only `tests/test_operator_pairing_ui.js`.

**Nu rula orbește toate fișierele cu același stdin/argv:** cinci teste cer
capturi reale sintetice. Un folder lipsă sau un pipe fără producător nu
este test trecut și nu se reconstruiesc răspunsuri.

- `test_operator_import_rehearsal_ui.cjs`: producătorii
  `test_operator_import_rehearsal.RehearsalTests.capture_09_alpha_pipe`,
  `capture_10_beta_pipe`, `capture_11_partial_pipe` din sursă read-only,
  fiecare proces fresh, pipe anonim direct către Node, fără fișier bearer.
- `test_project_pump_ready_history_ui.cjs`: rezultat/capturi reale
  sintetice fresh de la `SamePinPresentationTests.test_p01_actual_render_then_five_get`
  și `SamePinPresentationBTests.test_p01_actual_render_then_five_get`;
  directorul `returned` este argumentul, fără substituirea exemplelor.
- `test_project_file_tree_ui.cjs`, `test_project_file_text_preview_ui.cjs`
  și `test_project_file_import_ui.cjs`: capturi și regresii separate
  NZ697; nu sunt modificate sau pretinse ca rulate în acest mandat.

## Măsurători

| Grup | Rezultat |
|---|---|
| 25 fișiere independente node:test | 218/218 corpuri PASS, zero skip |
| Handoff (inclus în 218) | cap 12 s a întrerupt după 11 PASS; rerun 35 s: 13/13, 12,738 s; nu este hang demonstrat |
| Legacy direct | pairing PASS, INT02 PASS, STOP 4/4 PASS, NZ262 PASS (nemodificat) |
| R1 pipe actual fresh A/B/partial | 3 producători Python PASS, 15/15 Node PASS, zero skip; capture private prin pipe |
| PUMP same-pin actual fresh A/B | 2 producători Python PASS, câte 2/2 Node (4/4 total), no physical input; probele anterioare NOT_RUN nu au fost reluate/reconstruite |

În total 237 corpuri node:test observate în acest mandat, plus cele 7
scenarii direct legacy. Testele PUMP au returnat numai terminalul și cele
patru corpuri reale *sintetice* deja verificate de autoritatea protejată
current; fără browser, hardware, provider, listener sau START.

Un loop de așteptare din `test_project_pump_input_ui.cjs` rămâne un risc
de liveness latent; 544-09, 544-10 izolat și full 12/12 au trecut efectiv,
deci nu a fost modificat fără defect reprodus. Timeout-ul exterior
rămâne necesar pentru orice regresie nouă. Nu sunt teste UI native sau
confirmări de pornire reală.
