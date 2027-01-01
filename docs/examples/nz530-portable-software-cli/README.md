# Validator CSV portabil — calificare CLI pe Linux

**GO_PORTABLE_SOFTWARE_CLI_SYNTHETIC_LINUX_ONLY** · 23/23 invocări CLI directe + 20/20 teste unitare publicate, executate efectiv. Numai date sintetice locale și sursa fixă de încredere. Nu este o lansare NAZERA și nu este un program generat prin inferență.

## Utilizare

Dintr-un checkout verificat, folosește un Python 3.10+ **deja instalat** și de
încredere, cu cale absolută, fără launcher/PATH/instalare automată. Aceste
comenzi sunt pentru exemplele sintetice publicate, nu pentru proiect client.

Windows CMD (instrucțiuni, **NOT_RUN pe Windows**):

```bat
set "PY=C:\CALE_CATRE_PYTHON_INSTALAT\python.exe"
set "ROOT=C:\CALE_CATRE_CHECKOUT"
if not exist "%PY%" exit /b 3
if not exist "%ROOT%\docs\examples\nz521-selected-software\validator.py" exit /b 3
"%PY%" -I -S -B "%ROOT%\docs\examples\nz521-selected-software\validator.py" "%ROOT%\docs\examples\nz530-portable-software-cli\valid.csv"
set "RC=%ERRORLEVEL%"
echo Exit=%RC%
```

Bash Linux (din root-ul checkout-ului, setează calea Python verificată):

```sh
PY='/cale/python3'
"$PY" -I -S -B docs/examples/nz521-selected-software/validator.py docs/examples/nz530-portable-software-cli/valid.csv
rc=$?
printf 'Exit=%s\n' "$rc"
```

**Acceptare:** numai exit 0 și singura linie completă `VALID rows=2` pentru
exemplul valid, fără alte diagnostice. Într-un viitor test pe date proprii,
N trebuie să fie numărul de rânduri stabilit independent. VALID verifică
forma și limitele datelor, nu faptul că inventarul reflectă stocul real.
Pentru [invalid.csv](invalid.csv), înlocuiește doar ultimul argument:
`INVALID QUANTITY` (exit 2, test negativ corect, nu acceptare). Exit 3 și
`REFUSED` = cale/argument/I/O refuzat. Orice alt exit, stdout disparut/parțial,
divergență între mesaj și cod sau eroare la prezentarea rezultatului = **HOLD**;
nu raporta VALID și nu relansa automat asupra unui fișier necunoscut.
Capturează codul imediat după comandă. Utilitarul nu scrie fișiere;
redirecționarea shell spre un fișier existent poate însă să-l trunchieze chiar
înainte de validare. Nu redirecționa peste input/rezultat anterior.

### Intrare pentru o viitoare aplicație reală

- Alege numai datele proprii/autorizate, dintr-un director local canonic privat
  verificat de operator și fără symlink/junction/reparse, hardlink, alias,
  mount/UNC/network folder sau acces de la alt proiect. Nu folosi path-uri
  arbitrare furnizate de altcineva. Nu presupune că CLI verifică strămoșii căii,
  ownership-ul sau izolarea proiectului; **nu este o frontieră de autoritate
  NAZERA**. Verificarea manuală nu este protecție race-proof; dacă există
  ambiguitate, concurență sau date din alt proiect: HOLD. Nu importă automat
  CSV în proiect, nu modifica extensia pentru a ocoli intake text-only.
- Păstrează originalul; dacă testul autorizat necesită o copie, pregătește-o
  explicit, local și compară bytes/schema. Contractul este ASCII, LF final,
  antet exact `item_id,quantity`, 1–32 rânduri, max 4096 B, ID unic 1–16
  caractere A–Z inițial și apoi A–Z/0–9/underscore, cantitate canonică 0–9999
  fără zerouri inițiale (exceptând 0). Fără CRLF, BOM, ghilimele, escape sau
  spații. Un export CSV din editor/spreadsheet poate avea CRLF sau BOM;
  validatorul refuză, nu normalizează și nu pretinde suport CSV general.
- Completează [fișa proiectului real](../REAL-PROJECT-INTAKE.md) cu problema
  proprie, schema aprobată, un caz normal/limită/invalid/I/O și rezultatul
  așteptat înaintea execuției. Dacă schema nu coincide, trebuie un contract
  nou, nu rescrierea liniilor pentru a obține un PASS cosmetic.

Sursa, testele și dovada publicate anterior în [nz521-selected-software](../nz521-selected-software/) rămân **identice**. `CLI_EXECUTION_NOT_RUN` descrie etapa istorică, nu este rescris retroactiv: aici se califică doar rularea explicită a utilitarului standalone.

## NZ760 — observații operator actuale (fără schimbarea validatorului)

Bază `c69c237b8289e4572e4e9f30b6ec44c9403c8847`, tree
`40bee891c0dd67b7166e605ce41559b3416813ca`. Linux nonroot, `-I -S -B`,
umask 077 explicit, env și director privat. Actual CLI pe copii sintetice:
valid exit0 `VALID rows=2`, invalid exit2 `INVALID QUANTITY`, CRLF exit2
`INVALID FRAMING`, BOM exit2 `INVALID ENCODING`, final-link și absent exit3
`REFUSED`. Într-un root temporar cu două directoare sintetice distincte,
`alpha/alias/other.csv` (alias symlink către `peer`, leaf regular) a dat
**exit0 `VALID rows=1`** deși bytes aparțineau celuilalt director. Nu a
reflectat date brute, dar a citit fișierul aliased; `_read_explicit_file`
verifică leaf-ul, nu lanțul de strămoși și nu autoritatea de proiect.
Cu stdout conectat la pipe închis, același input valid a dat **exit120**,
interpreter `BrokenPipeError`, niciun rezultat livrat. `main` tratează
`print` OSError drept 3, dar flush final al interpreterului poate schimba
codul: contractul normal 0/2/3 presupune canal de ieșire funcțional.

8 invocări efective (7 cu rezultat normal, una cu stdout eșuat), 20/20 teste
unitare independente originale PASS prin `unittest`, 6/6 hashuri
source/test/manifest/exemple neschimbate și bytes ai copiilor neschimbați.
Audit child refuză orice socket, urllib.Request, subprocess/fork/exec;
nu s-au folosit date reale, rețea, provider, native sau START. Nu este o nouă
calificare kernel/Windows. SHA256 loguri locale nepublicate:
`06c06dbf34cccec7ae0067d2f1bf793b11e156343cb1b09ac62a7e7ac9ed5843` (CLI),
`7c555c577c4bdf5f9bb0c770c01ec0de0b8617e233678fbd2408228c6c427c10` (unit).
Sursa validator SHA256 `4b2b5798be45b379679009491395737a2803233b0422a630f181155fed3400ae`
este fixată în policy/schema software, delivery/HTTP și NZ600; nu am repinat
sau schimbat codul ori oracolele. O frontieră de citire izolată cu verificare
ancestrală trebuie calificată separat în P, nu pretinsă aici.

## Dovezi reale (campania istorică NZ530)

Bază exactă `771ac10966a0ffe60e9f0fbb2f03943d67b3d46f`. Linux 6.18.64 x86_64, glibc 2.41, CPython 3.12.16; UID/GID 1000, umask 0077, `env -i`, `-I -S -B`. Fiecare caz într-un proces separat, stdin închis către date, cwd privat gol, sursă și fixture montate read-only, rădăcină de mount read-only. Bubblewrap: user/PID/IPC/UTS namespaces, capabilități eliminate, numai runtime Python/biblioteci sistem și cele trei directoare sintetice; lipsesc /home, /root, /etc, /workspace, /proc. Preflight inert: `PR_GET_SECCOMP=2`, `PR_GET_NO_NEW_PRIVS=1`, creare locală AF_UNIX refuzată EPERM înaintea oricărei conexiuni; doar LC_ALL/PWD în mediu. Filtru kernel seccomp interzice socket/socketpair/connect și toate căile de socket enumerate, io_uring, fork/clone, ptrace, acces inter-proces și mount/setns; fără FD-uri de rețea moștenite. Prima prevalidare inertă cu namespace de rețea a refuzat NETLINK_ROUTE (EPERM); niciun cod produs nu a rulat atunci. Campania a folosit filtrul seccomp explicit, **nu** pretinde un namespace de rețea separat. Niciun acces la rețea/provider/chei, date client, model sau profil NAZERA. Toate comenzile sub 5 s; campanie 2.040502 s (limită 180 s). Preluare inițială text a adăugat un LF la manifest; corectat prin octeții Git base64 și verificat înainte de orice execuție, toate cele patru pin-uri exacte.

### CLI: rezultate observate

În izolator argv a fost `python -I -S -B /source/validator.py /inputs/<caz>.csv` (V01–V14; cele două exemple cu nume exacte). Pentru R01–R07: fără argument, două căi explicite valid.csv/invalid.csv, /inputs/absent.csv, /inputs/directory, /inputs/final-link → valid.csv, literal `https://fixture.invalid/input.csv`, /inputs/fifo. URI este refuzat înainte de lstat/open prin controlul static exact din sursă; nu s-a încercat rezolvarea lui. FIFO creat local și refuzat în 0.027909 s. Toate stdout exact o linie cu LF, stderr gol; exit observat = oracle independent.

| Caz | Intrare | stdout exact (plus LF) | Exit | Secunde |
|---|---|---|---:|---:|
| V01 | două rânduri | `VALID rows=2` | 0 | 0.056337 |
| V02 | un rând | `VALID rows=1` | 0 | 0.053685 |
| V03 | antet greșit | `INVALID HEADER` | 2 | 0.064385 |
| V04 | ID duplicat | `INVALID DUPLICATE_ID` | 2 | 0.077834 |
| V05 | zero inițial | `INVALID QUANTITY` | 2 | 0.050305 |
| V06 | cantitate >9999 | `INVALID QUANTITY` | 2 | 0.106171 |
| V07 | ID minusculă | `INVALID ITEM_ID` | 2 | 0.036241 |
| V08 | câmp suplimentar | `INVALID FIELD_COUNT` | 2 | 0.038431 |
| V09 | CRLF | `INVALID FRAMING` | 2 | 0.043835 |
| V10 | LF final absent | `INVALID FRAMING` | 2 | 0.084581 |
| V11 | non-ASCII | `INVALID ENCODING` | 2 | 0.042463 |
| V12 | 4097 octeți | `INVALID SIZE` | 2 | 0.052461 |
| V13 | doar antet | `INVALID ROW_COUNT` | 2 | 0.036276 |
| V14 | 33 rânduri | `INVALID ROW_COUNT` | 2 | 0.039528 |
| EX_VALID | valid.csv | `VALID rows=2` | 0 | 0.033077 |
| EX_INVALID | invalid.csv | `INVALID QUANTITY` | 2 | 0.049286 |
| R01 | fără argument | `REFUSED` | 3 | 0.038431 |
| R02 | două argumente | `REFUSED` | 3 | 0.026090 |
| R03 | fișier absent | `REFUSED` | 3 | 0.023999 |
| R04 | director | `REFUSED` | 3 | 0.033694 |
| R05 | symlink final în fixture | `REFUSED` | 3 | 0.028906 |
| R06 | literal URI | `REFUSED` | 3 | 0.025705 |
| R07 | FIFO POSIX | `REFUSED` | 3 | 0.027909 |

### Integritate înainte/după (SHA-256, octeți, dev:inode)

Toate cele patru artefacte verificate independent față de pin-urile originale; toate datele regulate și inventarul (inclusiv tip, symlink, FIFO, director, mode, owner, mtime/ctime) comparate după **fiecare** proces și la final. Zero schimbări, zero fișiere suplimentare, cwd rămas gol. Dev:inode de mai jos sunt doar identități ale fixture-ului Linux aruncabil, nu identificatori portabili.

| Fișier | Bytes | Dev:inode înainte = după | SHA-256 înainte = după |
|---|---:|---|---|
| inputs/V01.csv | 31 | 39:157 | `8ffdeb71af8a604bfcb0fd41739ab401584240f0fa24295954a397265f49be9f` |
| inputs/V02.csv | 21 | 39:158 | `90c083777c119ad188d5b398e4998b2293ef908fb39df77ad3aff4e14ee94731` |
| inputs/V03.csv | 21 | 39:159 | `944a4fac6032ac583e243f00e1621b52fc12b1f7f79cff806a5dd194684c3b8b` |
| inputs/V04.csv | 27 | 39:160 | `0387f08e81faf92e7a5d80cbb0009e06330e38cf8c40c9e5714069a01d9567b6` |
| inputs/V05.csv | 22 | 39:161 | `26e8c5f37590abc242680bd7335a4e11a77350c28d414b6424c57180097ffaf9` |
| inputs/V06.csv | 25 | 39:162 | `7ee7b91cbaf78b6675980ba86c3340b2881db1bb8cb91b8ed18c0b8ba9514179` |
| inputs/V07.csv | 21 | 39:163 | `a5f12a1edc1f250280b8227a3a19300ebfc7f0d0426140935cad6776c4ec1003` |
| inputs/V08.csv | 23 | 39:164 | `538e4b3d52733b5108aa9bc82946dffe92ae5e764a9a59c92925bafb3164c183` |
| inputs/V09.csv | 22 | 39:165 | `331f593e7a60a4939f5a6dc8a2da955f3680c9be6a4ad805c37f1a519d008236` |
| inputs/V10.csv | 20 | 39:166 | `84fd9158bcf9faf375befd6c9f7e426f4224335ed07afe400b4a67479b290eaa` |
| inputs/V11.csv | 21 | 39:167 | `8ae3a95c75cd0387082d4670f8c078245dcaaa2a87f42553506806002e30f6a3` |
| inputs/V12.csv | 4097 | 39:168 | `3e97197f4b8d46a893067c94ab15e195e3d97fb5f24eede5ef047b571240d92b` |
| inputs/V13.csv | 17 | 39:169 | `175bda915be5969cf5bca4df69532eb15eb18086e1a676fd8b96c8b83f0001f8` |
| inputs/V14.csv | 205 | 39:170 | `700f35f34f39a1640272769fa13553fd248868021ec8a6a80cc257bbb0dce758` |
| inputs/invalid.csv | 23 | 39:172 | `f0ab1a68a94ad9c88a86d466a997f6d8e710752f3f5565240ecf8af6e84e5223` |
| inputs/valid.csv | 31 | 39:171 | `8ffdeb71af8a604bfcb0fd41739ab401584240f0fa24295954a397265f49be9f` |
| source/README.md | 2135 | 39:112 | `24c4be5bce1f2eda974971a6aafb61aabb6b61be710a7bff15965b018c14cd8c` |
| source/test_validator.py | 6415 | 39:111 | `487974f6a4dd333cbf9a9c44c5e925aabfe40e1bfb51c26be76ef69aa3ab2d12` |
| source/validator.py | 5653 | 39:113 | `4b2b5798be45b379679009491395737a2803233b0422a630f181155fed3400ae` |
| source/verification.json | 1245 | 39:114 | `4ce7517f2ecb8a301e09a57357b8408953c70a6dcd3c20043c810c614e8a01cc` |

Obiecte neregulate: director 39:173, symlink 39:174 (țintă literală valid.csv), FIFO 39:175; identice la final.

### Testele livrate, nu substitute

Exact `test_validator.py` publicat (cu import din `validator.py` verificat). Fiecare dintre cele 20 de corpuri preexistente a rulat o singură dată în interpreter separat, cu `python -I -S -B -c`, `sys.path.insert(0, '/source')`, import real validator/test_validator (ambele `__file__` verificate), `unittest.TestSuite([test_validator.SoftwareCsvValidatorTests(nume)])`, TextTestRunner(verbosity=2). Fără monkeypatch. Fiecare exit 0, un test, 0 erori/eșecuri/skip. Stdout literal mai jos (— = gol), stderr a raportat numele exact, `... ok`, `Ran 1 test`, `OK`.

| Test | stdout (plus LF dacă prezent) | Exit | SHA256 log brut |
|---|---|---:|---|
| `test_01_two_rows_zero_and_upper_quantity` | `V01 VALID 2` | 0 | `d10a0fa67949d78e7761c123e8e353fc13cf2e33fde2fd4c9caddbc2b8c2c586` |
| `test_02_single_row` | `V02 VALID 1` | 0 | `fcdd5689eeb339f34a142198d5805662dd26e77286ae6558d23e25583a108f12` |
| `test_03_wrong_header` | `V03 INVALID HEADER` | 0 | `ed744b448c1a20fa8fc1431663c95176148c30346784e8a144471401d864ed63` |
| `test_04_duplicate_id` | `V04 INVALID DUPLICATE_ID` | 0 | `0be6d619c7626891046bbf5fe8fbd5f8b9c7f5b52c5d65c8b2127ee2b6897427` |
| `test_05_leading_zero` | `V05 INVALID QUANTITY` | 0 | `a135d6fd4256453e3291f52e1adc2093114c1400b67af4da3c66042baf9dd79a` |
| `test_06_quantity_overflow` | `V06 INVALID QUANTITY` | 0 | `18d93ff098d3860258435007545c102d23b90bdcfd707e50003381e8175d5ff3` |
| `test_07_lowercase_id` | `V07 INVALID ITEM_ID` | 0 | `e6443289b8e5ec0ff44b59e40bb92ab5cc8a9a0f7918a420bc998244252b7c4f` |
| `test_08_extra_field` | `V08 INVALID FIELD_COUNT` | 0 | `1a3cb71cc951946e729628e0bb29fdece4190e0a600c7e1053facae936d1fb3f` |
| `test_09_forbidden_crlf` | `V09 INVALID FRAMING` | 0 | `a4928a794112f37a257a0f9845dc8dff23cc340353722298324f754fd85505d8` |
| `test_10_no_final_lf` | `V10 INVALID FRAMING` | 0 | `3ce0e942dcb48bf632518265cedbe4c32effd6d6634295c136e66dabc96f7458` |
| `test_11_non_ascii` | `V11 INVALID ENCODING` | 0 | `09902a8ff93045cfb35c4da6bd297408a7c8fae4f0a3fdcf6c4a69937fabd54b` |
| `test_12_oversize` | `V12 INVALID SIZE` | 0 | `0db30f5e2b5fd8bcaf7a01bf6109a6d0273b3bf3de88cd27e394a7fe11a26505` |
| `test_13_no_data_rows` | `V13 INVALID ROW_COUNT` | 0 | `0d872ce299976288c200132b384607cb9774e75c326f0fdd3a7780103202bf78` |
| `test_14_thirty_three_rows` | `V14 INVALID ROW_COUNT` | 0 | `ffafa4f0e53e81e8ef13b6fb4b96bf1e7721477381fc94dcd486f42aa853c78f` |
| `test_15_id_quantity_and_row_boundaries` | — | 0 | `3d77a893da6cc7daab06568d1ec4fcf4004040f4af11b337144859db00a67b9e` |
| `test_16_byte_boundaries_and_precedence` | — | 0 | `2102b46f4f7bf42f07699e438c8e5865df662b0b7d3f406e79df74395678a48a` |
| `test_17_exact_input_type_without_coercion` | — | 0 | `5842a126be491420dd9a645efe4c07bc889d4d6ccd897e1438f9c0fe10a4a0ec` |
| `test_18_framing_has_no_normalization` | — | 0 | `a7e169ad00b3614cf51b4250568aef33bbc72b04cb7480d699e28b58686c0777` |
| `test_19_multidefect_exact_error_priority` | — | 0 | `578209b76c64733e02ff260bb9f7e5bc73a7796d225b1b06f90e743acdee62ec` |
| `test_20_typed_immutable_no_data_reflection` | — | 0 | `fc8897635a83618b388aca9ba9c453cafa32858ae0ddb03369e98862a817ac8c` |

<details><summary>Hash-uri loguri brute CLI și controale</summary>

Logurile efective au păstrat argv, octeții stdout/stderr în hex, exit, durată și egalitatea snapshot. Tabelele de mai sus redau rezultatul, fără a adăuga fișiere de harness în produs. Hash-uri ale logurilor brute din calificare (nu dovadă de autoritate):

```text
a2b38a735c0d9f93902986356f6b4827bcca03b14167f30ea6aca93dacea558a  V01.log
4bfb248e72911bc8f14132d2a984e8d20487631d38d7509628e0bdffd7d1d249  V02.log
9a74ddd05e8b94fccc4a8f8a9641836328fae742303ec405abeaa2730656fac4  V03.log
7b1b0498feefc155c55689ff2d9cb57a024ed3e1eca10b4daccace8a8d8d3db5  V04.log
d3e3f32d0ab8ed4bd37f9ef4575d3e76df01ca3b812e9e2b011368e0f322fab1  V05.log
3f10b41f639d1525906e8350140655308a69b4bcd5b79ecc7aeffe45c70f1118  V06.log
a62d31bc24e2ee71f23ca556a64c426574887462ee67853d0aa41c0889c1f245  V07.log
079f6c6dc769097c8af4c4157adc7f2319c6f1c4d38fa67ddd204a0ba22ac144  V08.log
0528131b1a09cca26137d2b312bf9f33b2b23fb089fcd01ffd81e54f673c93c6  V09.log
6aa1f85e4dc4963ba81f1563ed3d1003eb3f749628830077d7320865d03effa9  V10.log
e186c5031e33f32dab7926a911b7c0bc0728c7501b86711827f378c32741bbb1  V11.log
2713d5e10a34e20169acb0695456df0f84bc9707498746aa146b27094ed4b78f  V12.log
d28fd4b5cf00bffbbefb9ab8e7a245e955782f71c1a5ccedc17851f88521fd7a  V13.log
e2d31c7d907fc42d0059def4d00fdaddb9f9c5e8b7bf4f5d0d197e65e7cf8ebf  V14.log
1839a7a43f81112fec846fdb80e284d87d535f09430870011aa688866f142dca  EX_VALID.log
2406e7ffe4dc4dbff508456a0d0c9665f3a3c83b2b1b5a880583b618b066d558  EX_INVALID.log
814ffae244dd033afba17e5f6a574c50f6ded7665cc931c03903aa218349d786  R01.log
99d0fd98629d1bac0788f2f0368397f01e7027c5139169262709d8543b4961de  R02.log
1c00aba82daf40ccc545428a39f0d0fa7e35a15b30670afad3bf70a710b1421f  R03.log
614d2990f1936ecbb128bc96bf25a1b53fabf479377531aa2b4833c9be74e490  R04.log
b8719531ee61a8bd78a44d590f930ec0fb1e9baa0852f59a33bd2db4a5920b7f  R05.log
6f93b27a33865e6bce65ac3123bc0cf9dd5acd434ce6e447d34106c025f733c6  R06.log
157c98c2f58926f5c6bdb3d109f9838cd1f270f91bafc6e271cf603de02539fd  R07.log
e4d9b061781ace4260c59e239e77d202ff07dc339483f24960663678651135fe  before.log
e4d9b061781ace4260c59e239e77d202ff07dc339483f24960663678651135fe  after.log
2943c0222438250d592cd4af0fded99445640eab19694f729242d070c91f2e78  controls.log
ff61ff369e9d442eb8b4d15b1c5d2347f772541abf93b64e2576752d2047dd74  preflight.log
3f74c2eca22b246052dbbf2f4efa96f6d4fda1a4f991a7f5526a063ac31ca173  summary.log
5cb6a8a3588e60fb3260cdd758d5e776feb544b2df0ac3f3d3f480cc97929784  campaign.log
1757e33d61ed893239f9400a0133bc8aec85f286918783340873bab267d59891  qualify.py
0a92a69fb2b3c700cf037b45b428623bcdd6b881fe873ba225fae1104d94465a  deny.bpf
```

Preflight stdout: `ISOLATION_OK 1000 3.12.16 ['LC_ALL', 'PWD'] ['empty', 'inputs', 'lib', 'lib64', 'opt', 'source']`; stderr gol, exit 0. Seccomp filtru SHA-256 mai sus; snapshot before și after identic. Recordul final: 23 CLI, 20 teste, 0 scrieri neașteptate, paritate adevărată. Nicio comandă CLI sau test nu a necesitat retry.

</details>

## Limite

Concluzia privește numai acest exemplar fix și intrări sintetice, pe Linux în izolarea observată. Nu califică Windows/native, filesystem ostil sau race-uri, CLI din runtime-ul NAZERA, real-client autonomous software engineering, inferență, START, integrare sau activare. Nu acordă drept de execuție. Learning OFF · Restricted · Free-only · Decision2 OFF.
