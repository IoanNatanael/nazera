# NZ743 — Import CSV și previzualizare literală: HOLD la frontiera fixată

**Bază exactă:** `274e40b6a007c8d428b0f9d02948bc96f41d21c5`, tree
`b8f8910b250d4d61d49f03c2bca88c2ba34a3277`. Nu s-au modificat modulele de
produs, UI, parser, pinii existenți sau scope-ul de autoritate. Adăugarea
simplă a extensiei CSV este **HOLD** în această misiune, nu pentru că formatul
CSV este intrinsec periculos, ci pentru că traseul real este fixat de o
frontieră deja calificată care trebuie păstrată bit-exact.

## Traseul verificat în sursa actuală

- `http_routes.py:file_tree_token/file_tree_tokens`: basename portable ASCII,
  fără hidden/special/DOS/trailing-dot, max100 chars, 5 segmente/512 total;
  `parse` pentru `file-text` cere ultima extensie exact lowercase `.txt/.md`.
- `project_file_import_fixture.py:_shape` (173–196) verifică același token și
  extensia `.txt/.md` pe intake **independent aprobat**. `_detached` (198–) refuză
  co-enablement cu preview/tree active; un import nu creează automat un permit
  pentru citirea conținutului. Preview metadata + confirmare independentă,
  source descriptor/EOF/digest, stage exclusiv, link atomic/no-overwrite,
  readback/reconciliation, STOP, owner/consent current rămân separate.
- `project_file_text_preview_fixture.py:_shape` (86–103) verifică separat
  basename `.txt/.md`, leaf single-link, mod privat/deținut, size 1..65536.
  `_decode` (158–165) este UTF-8 strict, fără BOM, NUL sau control nepotrivit;
  tab/LF/CR literal permise. `_checked_file` reobservă owner/pin/session,
  selecția exactă și STOP, exportul are fence, o singură eliberare.
- `static/ui.js:1218–1221`: eligibilitate `.txt/.md`; `:1328` folosește
  `body.textContent` pentru text literal. `static/project_file_import_ui.js:132–144`
  are filtru distinct de basename pentru metadata import, nu un file picker
  general. Decoderul comun nu parsează spreadsheet, formule, Markdown HTML
  sau conținut executabil. `app.py` nu activează fixture în producție.

Extinderea completă ar avea nevoie de **un singur helper Python** bazat pe
`file_tree_token` care permite `.txt/.md/.csv` exact lower-case, folosit de
router, import și text preview; UI ar oglindi allowlist-ul în cele două
locuri fără să devină autoritate. Extinderea doar a backendului detached sau
UI lasă comportamentul inconsistent. Nu am procedat astfel din motivul de
mai jos.

## Blocaj de integritate concret, măsurat

`project_file_import_r2_dispatch_fence.py:PINS` include exact:

| Fișier | SHA-256 actual și pin |
|---|---|
| `http_routes.py` | `738c74195c0b7a35b70b9142528f1c5cfe1549c9897ff0aa42c8903e661478cc` |
| `project_file_import_http.py` | `5e0d21337295c4c14aa561d3f71e9a8c9ad122d2ca2d709c79f62fbfb8663860` |

`_parser_parity` (136–150) verifică și `pre._seam_parity()` (prebind separat
cu `app.py`, rehearsal și run-import fixate), tip/owner implicit de source
quiescent, inode/stamp/size și SHA exact înainte de clasificarea R2 socketless.
Măsurat actual: pre-parity `True`, parser parity `True`.

Am copiat cele două fișiere pinned **exact** într-un root temporar și apelat
funcția reală `_parser_parity` asupra copiilor: `True`. Am schimbat numai
literala de sufix din copia routerului (`.txt/.md` → `.txt/.md/.csv`), fără
import sau execuție a copiei modificate. SHA-256 nou
`a163bf50de8beef0e74fcd7185c27cb70b9524bc225054c982da6ce946bf03e4`;
parity real `False`. Am revenit la root-ul original și parity este `True`;
octet cu octet sursa originală neschimbată. Orice extindere necesară a routerului
actual schimbă pin-ul, deci ar opri calificarea R2 existentă. **Nu repinăm,
nu scoatem `_parser_parity`, nu introducem bypass/monkeypatch în produs.**

## Teste efective

`tests/test_project_csv_intake_boundary.py` (3/3 PASS):

1. `test_exact_pinned_r2_parser_refuses_even_single_extension_change` —
   reproducerea de copii private și SHA/parity de mai sus.
2. `test_actual_csv_import_and_literal_read_hold_before_owner_or_content` —
   input sintetic `measurements.csv` cu două rânduri, intake și file owner
   independente/proofs actuale. Bind și import preview HOLD înainte de owner,
   SQL, open/read; destinație absentă, stage gol, bytes+anchor paritate.
   Separat file-text HOLD înainte de aceleași IO; sursa neschimbată.
3. `test_socketless_csv_route_refused_before_owner_while_text_still_valid` —
   Handler real fake-wire: CSV/CSV uppercase/hidden/DOS/double-extension
   GET400 înaintea owner/IO; `.txt` actual GET200, exact text literal,
   fără autoritate, paritate. Nu există import implicit sau fallback.

18/18 metode originale PASS, fără editarea oracolelor: 4 import HTTP
(`c01`, `c02`, `c12`, `c14`: root/subdir, collision/EEXIST, STOP/izolare),
4 text HTTP (`x01`, `x02`, `x04`, `x17`: root/subdir, 64KiB, STOP/owner),
și toate cele 10 R2 socketless dispatch. Raw SHA-256 locale:
- nou: `d11efec1be908686f70210380de5f8f40b834617b25afdd83e9143456826c4e5`
- regresie: `916235bdc18a55822bdecf18c0ee4bb535b0f28083a5169ac60d60aab86475b9`

Linux nonroot, `-I -S -B`, `umask077` explicit, HOME/TMPDIR/RSA_DATA private
separate per selector, Restricted. Python audit guard refuză socket, urllib,
process/fork/exec și SQLite în afara disposable root/in-memory; credential
stub load=None, save/forget forbidden. Zero audit denials și skips. Nu este
o nouă calificare kernel no-egress, native, listener, browser sau START.

## Alternativa practică și următoarea misiune

Acum operatorul poate păstra CSV-ul original în dosarul propriu și poate
pregăti separat o fișă `.md` (doar schematică: sursă, unități, nume de coloane,
criterii, nu renaming de CSV pentru ocolirea gate-ului), ca în
[fișa proiectului real](../examples/REAL-PROJECT-INTAKE.md). Modelul de calcul
hidraulic NZ533 acceptă deja parametri numerici expliciți și există un input
parametrizat sintetic PUMP, nu generic CSV. Acest lucru nu autorizează
import/rulare reală; datele reale rămân local, START HOLD.

Pentru CSV end-to-end: **candidat versionat separat**, exact nou allowlist și
parser/HTTP/import/text/DOM source pins aprobate independent; requalificare
R2 pe noul source manifest/owner/current gate, fără reinterpretarea pinului
vechi. Importul și preview-ul rămân două sesiuni/permise independente, nu
co-enable. Retestare source/owner/digest/STOP/collision/no-overwrite/64KiB/
UTF-8 strict, foreign scope, lowercase only, MIME JSON literal, formula-like
text și HTML afișate numai prin `textContent`, fără interpretare spreadsheet,
auto-open, macro sau export către un model. Cazurile vechi `.txt/.md` trebuie
să treacă pe identitatea nouă; R2 vechi rămâne fixat, nu promovat prin repin.
