# NZ570 — Gard de release pentru repetiția R1 (F01/F02)

**F01_CLOSED_SYNTHETIC / F02_CLOSED_SYNTHETIC / GO_SYNTHETIC_OPERATOR_IMPORT_REHEARSAL_R1_SOCKETLESS / HOLD_R2_ACTUAL_BROWSER_CLIENT_NATIVE.** Corecție candidată strictă, nu lansare. Bază exactă NZ569 `8005bc7866863b8555a943658e3789c48dd6499c`, arbore `2a67bea5501189d3ae1fb9484d6e46d991d47a4f`, 680 blob-uri. Contract NZ568 `3b842e5a39595be702e4e4b6ccc10d20fe88cd7c`; raport NZ569 `c45b7338c4fd176c57ada9beceda0f607d66650f`. Learning OFF · Restricted · Free-only · Decision2 OFF · Capture OFF. B467 HOLD; I6 UNKNOWN/HOLD NO_REPLAY.

## 1. Două observații, păstrate ca istorice

F01: pagina LOCKED reală a fost 200; în timp ce read-ul efectiv CSS era ținut controlat, cererea distinctă JS a primit 403 din cauza lui `s.busy`; CSS 200, fără token/enrollment/destinație. Raw SHA256 istoric `1dd4a0c35f8dd9c236a0f03fd530ea56dc30f84953f384e97f7ba32e1ba18b22`.

F02: STOP real injectat imediat înainte de vechiul `app._stop_reply` după enrollment; răspuns în memorie 200 cu latch True, binding neconsumat, fără destinație. Raw SHA256 istoric `196fd18499b7415846edaf8dfe0ca8a042e99ccf0f225859be8acab37cfa2479`. Niciun bearer/cod secret reținut. Nu este dovadă de acces util post-STOP sau eveniment real de securitate. Nu am reutilizat sau reluat niciun profil diagnostic. Noile oracole au profile fresh, faulturi independente și numai streamuri în memorie.

## 2. Corecția limitată

**F01.** Trei sloturi exacte LOCKED (page/CSS/JS), claim one-use sub lock scurt, registru de tichete active cu handler/target/header snapshot și deadline original. Fără nouă autoritate. CSS/JS distincte pot fi active simultan numai după pozitivul real al paginii; dacă ajung în timpul return-ului real al paginii, așteaptă o singură dată Event-ul release-ului (remaining ≤1 s, fără lock). Fereastra legală începe numai dacă pagina are claim. Fără read owner/asset în așteptare. Duplicate, cereri premature/pair fără toate trei, scope/phase greșite sunt respinse înainte de owner/IO; ofertă LOCKED capturată o singură dată nu poate fi reinterpretată SERVED. Aceleași _asset/readback SHA/stat/fstat, SRI, actual export și fence. Release pozitiv numai după respond real, return observat și currentness/marker/assets/deadline încă valide. Pe timeout, STOP, drift, return incert al paginii/asset, HOLD sticky și wake; niciun claim repetat, niciun pozitiv dependent. Un răspuns posibil deja transmis rămâne istoric, nu pretendem anulare atomică. Pair numai toate trei releases pozitive și active empty; busy general rămâne serial pentru pairing, pagina enrolled și C.

**F02.** Success token response dedicat numai R1, one-use spent înainte de callbacks. Exact JSON și format/header vechi; fără înlocuire a `app._stop_reply`/ordinary pair/STOP. După enrollment, verificare independentă owner/slot/Store/lease/anchor prin _observe original, binding exact/FRESH, marker/header/handler/pin/currentness, toate trei assets pozitive și aceiași inodes/pins, session, STOP/closing/expiry/deadline. Serializare și settimeout înaintea ultimei reluări efective a gardului; încă o observație independentă și verificări metadata înainte de primul sendall real, fără lock pe wire sau owner. Nu răspunde cu token dacă STOP/drift este observat la ultima probă. Orice posibilă livrare pierdută, post-wire STOP sau timeout rămâne HOLD; niciun al doilea răspuns/replay. Doar pair_released pozitiv permite pagina enrolled. Afirmație de ultimă observație, **nu atomicitate fizică wire-STOP**. `token_current` verifică exact str, 43 chars ASCII, apoi secrets.compare_digest pentru input exterior; fără comparație directă == înainte de lexical gate, inclusiv GET enrolled. Comparație de identitate numai pointerii interni ai sesiunii reale. Structura capturează faza/tokenul sub lock scurt, fără owner; interstițiul legitim ENROLLING cu markerul C abia înscris verifică exact pointerul registrat, fără lock-uri imbricate. Pierderea observată e sticky, fără reactivare.

Nu există modificare app.py, http_routes.py, storage/export, Store/policy/SC/authority, engine, C bridge/A1/A2, static/UI, D390, alte rute sau grant. STOP normal și reserved rămân latch-first, independent de owner/IO și de așteptarea asset. Niciun listener/browser, niciun profile/client real, model/provider/credential/network/subprocess/native sau START.

## 3. Oracole noi efective, toate fresh

| Oracle | Efect observat |
|---|---|
| CSS ținut după citirea reală, JS distinct simultan; ordine inversă | 200/200; al doilea răspuns real ajunge înainte de eliberarea primului. SHA CSS și JS exact; duplicate403 fără owner. Pair abia după toate trei. |
| Două assets cerute devreme cu pagina ținută după respond real | 200 page / 200 CSS / 200 JS; zero owner/asset reads în wait, duplicate403. |
| Aceleași cereri devreme, return page pierdut, STOP, sau timeout | page memory200 istoric dar release neconfirmat; CSS/JS 403/403 sau close 0/0 la deadline; fără positive flags, HOLD, no retry. |
| Pair înainte de ultimul asset | 403, zero owner, challenge pending original neschimbat, fără token/enrollment/destinație. |
| Asset activ cu marker pierdut/restaurat, respectiv CSS return loss | HOLD sticky; la return loss poate exista CSS memory200 istoric dar css_sent=False, următoarele JS/reissue refuzate. |
| Ofertă CSS LOCKED întârziată în timpul parse, între timp alt CSS/JS, pair și page SERVED | stale CSS403, zero owner, fără reinterpretare SERVED și fără otrăvire a sesiunii valide; zero import. |
| STOP, marker restore, token rotation, close, owner loss, expiry, asset identity (same bytes new inode) la seam-ul efectiv settimeout după prima probă pozitivă | fiecare profil independent, binding real ENROLLED_FRESH, 1 probă pozitivă, ultima probă refuză, **0 wire bytes**, pair_released False, sticky HOLD. Următoarele enrolled page/preview/confirm 403, fără destinație/spend/witness. |
| External token strict | invalid type/subclass/length/non-ASCII zero compare_digest; token43 greșit și valid exact două compare_digest, GET enrolled wrong403, valid200. |
| Interstițiu legitim după actual bridge bind înainte de return | fără servire prematură/fallback; requesturile concurrente refuzate, după release token200 o singură dată. |

Toate pozitive/faulturi folosesc actual Handler, actual _asset/_observe, actual response in-memory, nu răspunsuri favorabile simulate. Faulturile sunt negative scheduling/identity/ack loss în fixture. Paritate actuală DB raw bytes/inode, raw anchor, source bytes/inode, peer bytes/inode, stage empty și dest absent pentru noile teste care nu importă. Historic diagnostics never replayed.

Într-o probă de dezvoltare F02, selectorul inițial a importat app înainte de bootstrap (eroare a harness-ului înainte de crearea profilului). Audit a refuzat engine la import; traceback și-a încercat accesul la guard (refuz). Fără actual engine import ori efect de profil/IO protejat. Raw SHA256 `83043650b63e89f2015691020b39949241edda116e4887b49dc45da12dc4d930`, ERROR, AUDIT_DENIALS 3, necontorizat PASS. Corectat exclusiv ordinea testului nou (bootstrap real înainte de app), fresh procese. Toate calificările finale au zero audit denials; nicio reluare de profil sau mascarea unui efect incert.

## 4. Regresii și cutoff

Traseele anterioare reale A36/B58 (fiecare 200→200→200, 3/4/3 checked exits, 3 opens total [2 A1+1 A2], 8 reads, un write/link/own unlink/6 fsync, nlink1, DB/anchor/source/peer parity) şi true link loss separat 200→503→200, 3/2/3 exits, 3 opens/6 reads/one write/link/0 unlink/2 fsync, nlink2 retained, original UNCERTAIN unchanged. Cancel şi STOP normal/rezervat original rămân. Toate 9 corpuri nonsecret și locked/CSS/JS SHA exact. Page enrolled raw SHA diferă legitim prin scope sintetic nou; normalizează aceleași valori SRI și marker route. Token/challenge în pipe anonim de test, fără fișier/log/URL. Actual full HTML-derived VM, 15 teste noi din NZ569 pe cele trei capturi originale de traseu proaspete + 195 VM vechi şi D. Nu executăm cele patru VM condiționale PUMP dependente de capturi neautorizate; NOT_RUN, no replay.

R2 rămâne HOLD: nu am calificat browser real, fizic listener/loopback, TTY real, WSL/Windows, client, namespace kernel/hostile same UID/crash sau durabilitate fizică. R1 actual socketless, nonroot Linux env-i, UMask077, -I -S -B, read-only exact source, 90s/selector, audit Python refuză operarea network/credential/provider/model/native/subprocess, stdlib ctypes/wintypes preload fără apel nativ. No mock bootstrap. Vechile teste folosesc propriile fixture/stubs istorice nemodificate. CLI R2 rămas fail-closed. No activation/START/main/merge/CI/repin/paid access.

## 5. Integritate și dovezi raw

**Actual final Python: 252/252 PASS (26 originale + 19 noi + 3 pipe captures = 48; 204 regresii originale). Node 210/210 VM (15 R1 +195 vechi) şi D PASS separat. Zero failure/error/skip în calificarea finală; AUDIT_DENIALS 0 pentru fiecare selector Python.**

Toate 680/680 source blobs obținute exact înainte de editare, 678/680 originale neschimbate; 2M+1A total, 681 final cu acest raport. Manifest sursă execuție pre/post identic SHA256 `fd24099761eff98e5cdafd647f2e85b8e7d5cbd7deec1a7b7c9e7488fb4e9b00` (680 fișiere înainte de evidență). Testele originale păstrate byte-exact ca prefix integral, numai append.

| Gard / runner | SHA256 |
|---|---|
| guard.py | `737ff829fe4eafbabfcb0f640caf15fb7520b58f1473046f490506bbe3fe4f5d` |
| run.sh | `d1be1dbae6cc5cbb8afd0120736b9b88f4e094fde06eaacf0313a50b96bf45b5` |
| oldguard.py | `cefccc3a8fef6542dd812b12076b45ccca564fdbac9b0f91a6458f9bf9e90ca9` |
| oldrun.sh | `2d867b8f3f363835045e582e2f8f9f1e2efff937d27db1773988e1cea64a876e` |
| pipe.sh | `ff83a5c14db1171829679df41dc4baca65a80675bebaf941c1761e55f2dbd53c` |
| delivered-node-run.sh | `2996da5d4a15c64f8a1a9e3ec3d8fb01f13968067e8fbb28ea36bbc26ea8fd89` |

### Delta exactă (hash-ul prezentului raport nu se poate include recursiv)

| Tip/cale | Git blob | bytes | SHA256 |
|---|---|---:|---|
| M `project_file_import_rehearsal.py` | `cbc48744a71c29f15e4742c1c7c55a1ecb6a941e` | 24822 | `f0b5ae6501150737152f436ababbb2108c06003586a7ef3d7361d7fbd8161f93` |
| M `tests/test_operator_import_rehearsal.py` | `9aeaa22f31ee4d9d05e3389b9af14adf609edff1` | 47697 | `cd5a9ac720f04a3419c8caf5a914d8cd025e504c1c2902c90469ebc1c69883ac` |

Prefix original test SHA256 `e562d877995b3052c2dd308995cf87fb29accf5e717e9dcb35a4427883b67011`.

| Cale | Blob bază | Parity |
|---|---|---|
| `app.py` | `8bec9e1ba911370e704740ca32bdc96394445388` | unchanged |
| `storage_paths.py` | `14f4f671ef8fddf6d0da3794765be2305402e1a2` | unchanged |
| `export_guard.py` | `1d6c3d966de81f28149604de95c62a885fc5552a` | unchanged |
| `http_routes.py` | `a0e8b34df745125cbcfaa7a97af2aa9e9e3df354` | unchanged |
| `project_file_import_rehearsal_fixture.py` | `7db57f5a5798e66a6ddb71e986dafc130241234a` | unchanged |
| `project_file_import_fixture.py` | `5866e234d025546a9788e7a82ab0790baf96e390` | unchanged |
| `project_file_import_reconciliation.py` | `9d3135f1e3104cd9d86150fccd545dedeb36419e` | unchanged |
| `project_file_import_http.py` | `81d3fd7233ca30317f4028b303965cc982bb85fa` | unchanged |
| `project_file_import_presentation.py` | `7539391a7a3dc3651c4447d0dc6052eeddd5e6fb` | unchanged |
| `project_file_tree_fixture.py` | `6ee62ab4f114cf0c3bae865b2defb79ff50e2d8f` | unchanged |
| `project_native_transaction_owner.py` | `c785bee443620d6032ec731756f7510d1a2cd448` | unchanged |
| `security_state.py` | `57a2bde352abae668b75f1f8500a973b8489149a` | unchanged |
| `security_control.py` | `be045b2144a85779b10e5e8f05ecfa6f6791ddc4` | unchanged |
| `execution_authority.py` | `cf13b3a0f6e89cff3cd9cc7d9d8a4dba8b31589b` | unchanged |
| `restricted_policy.py` | `8586975cae5e3cdeb564f5f2848d6a1853f592e2` | unchanged |
| `engine.py` | `8a5bfe7317bd188cf4bd68aeb106a1474eda5e18` | unchanged |
| `static/index.html` | `73d740fe3560aa8bb75425f4b1ac5df08aaedd00` | unchanged |
| `static/style.css` | `c41ef926da6df2bf70f56ee73a7740ca5b67ea8b` | unchanged |
| `static/project_file_import_ui.js` | `c4d1278777335c87347d603d038c015446b5e3da` | unchanged |
| `static/ui.js` | `9025f204d445bc03de2ffaace0b7d03379a4f2d4` | unchanged |
| `tests/test_operator_import_rehearsal_ui.cjs` | `a36fc1fbf52031c813e98e877c3bc2a2f9528bc4` | unchanged |
| `tests/test_operator_pairing.py` | `92cbab8f81925cce09815b769580a1508c9b80ce` | unchanged |
| `tests/test_stop_admission.py` | `3dd9ecd833287e19d77209caa967266b9335b992` | unchanged |
| `tools/operator_rehearsal/run_import.py` | `18453c0350216281c5e0852e88df20140f15b0f9` | unchanged |

### Corpuri nonsecret și counters reale

`test_04_alpha_socketless (test_operator_import_rehearsal.RehearsalTests.test_04_alpha_socketless) ... ACTUAL A 36 partial False checked 10 counts [('open', 3), ('read', 8), ('write', 1), ('link', 1), ('unlink', 1), ('fsync', 6)] 586dce9dee355ef6df04dda8344b696620832c5b798136ab241afe848bea6052 f81d996d93b8c39ef22aa0543fc82caf427fc7e61dfc2c1267922ff0f9466042 d6d87faf52544de858e4b17fb344cd98afcc1e41544b3bf073381211baea9945`
`PRESENTATION_BODY_SHA A locked:5fa9077b2317703d0356178117f905a6f337a471a5e535def542f64a70a21782 css:a75e9a2c238cb5dd96cc744732d8d1755f88be3399416ae4d042c9662fbaaa2b js:1ca8b0a543a499e69ea86a00b1bf8cd3cae28200ae185151165d3136a7525534 page:2acdf43833ff0b108852f40f981d9aa443b0b6b0ae4d1c8d85e373d41b36ac85`

`test_05_beta_socketless (test_operator_import_rehearsal.RehearsalTests.test_05_beta_socketless) ... ACTUAL B 58 partial False checked 10 counts [('open', 3), ('read', 8), ('write', 1), ('link', 1), ('unlink', 1), ('fsync', 6)] 3ec2ad8b82c01d8cc2bcb54d2477beb2dd2733ab9023a5b8147ffadbc7c6013a 0c92a5581e6a9843644e36e1cfc1f75519707ef4bbd768f1dddb7857ae94d139 d6d87faf52544de858e4b17fb344cd98afcc1e41544b3bf073381211baea9945`
`PRESENTATION_BODY_SHA B locked:5fa9077b2317703d0356178117f905a6f337a471a5e535def542f64a70a21782 css:a75e9a2c238cb5dd96cc744732d8d1755f88be3399416ae4d042c9662fbaaa2b js:1ca8b0a543a499e69ea86a00b1bf8cd3cae28200ae185151165d3136a7525534 page:27cbc34d677ea83378d26b20acf000c522b136653889c6af45eae411522ba5d2`

`test_06_actual_link_loss (test_operator_import_rehearsal.RehearsalTests.test_06_actual_link_loss) ... ACTUAL A 36 partial True checked 8 counts [('open', 3), ('read', 6), ('write', 1), ('link', 1), ('unlink', 0), ('fsync', 2)] 586dce9dee355ef6df04dda8344b696620832c5b798136ab241afe848bea6052 6c17070a7cc724f8aeabc06f228aaa542e458657aa732c68e8cf5b8596647030 68586d5271419400acb3f0be0b1d40c75023ee33359a6de6643e7416d15ef5af`
`PRESENTATION_BODY_SHA A locked:5fa9077b2317703d0356178117f905a6f337a471a5e535def542f64a70a21782 css:a75e9a2c238cb5dd96cc744732d8d1755f88be3399416ae4d042c9662fbaaa2b js:1ca8b0a543a499e69ea86a00b1bf8cd3cae28200ae185151165d3136a7525534 page:e13bf0c2f8631329bd17d36a8520eea6114dc47b15c5b5da802f50c22d58fe5f`

`capture_09_alpha_pipe (test_operator_import_rehearsal.RehearsalTests.capture_09_alpha_pipe) ... ACTUAL A 36 partial False checked 10 counts [('open', 3), ('read', 8), ('write', 1), ('link', 1), ('unlink', 1), ('fsync', 6)] 586dce9dee355ef6df04dda8344b696620832c5b798136ab241afe848bea6052 f81d996d93b8c39ef22aa0543fc82caf427fc7e61dfc2c1267922ff0f9466042 d6d87faf52544de858e4b17fb344cd98afcc1e41544b3bf073381211baea9945`
`PRESENTATION_BODY_SHA A locked:5fa9077b2317703d0356178117f905a6f337a471a5e535def542f64a70a21782 css:a75e9a2c238cb5dd96cc744732d8d1755f88be3399416ae4d042c9662fbaaa2b js:1ca8b0a543a499e69ea86a00b1bf8cd3cae28200ae185151165d3136a7525534 page:41550a2d6fa1ba2056da922d30fd9afc45fd012107b80af2b348ea1315f164d3`

`capture_10_beta_pipe (test_operator_import_rehearsal.RehearsalTests.capture_10_beta_pipe) ... ACTUAL B 58 partial False checked 10 counts [('open', 3), ('read', 8), ('write', 1), ('link', 1), ('unlink', 1), ('fsync', 6)] 3ec2ad8b82c01d8cc2bcb54d2477beb2dd2733ab9023a5b8147ffadbc7c6013a 0c92a5581e6a9843644e36e1cfc1f75519707ef4bbd768f1dddb7857ae94d139 d6d87faf52544de858e4b17fb344cd98afcc1e41544b3bf073381211baea9945`
`PRESENTATION_BODY_SHA B locked:5fa9077b2317703d0356178117f905a6f337a471a5e535def542f64a70a21782 css:a75e9a2c238cb5dd96cc744732d8d1755f88be3399416ae4d042c9662fbaaa2b js:1ca8b0a543a499e69ea86a00b1bf8cd3cae28200ae185151165d3136a7525534 page:266a2ea10616f3f5a0e0117903f272186490c9636d980bca50a3688d7b91f2d6`

`capture_11_partial_pipe (test_operator_import_rehearsal.RehearsalTests.capture_11_partial_pipe) ... ACTUAL A 36 partial True checked 8 counts [('open', 3), ('read', 6), ('write', 1), ('link', 1), ('unlink', 0), ('fsync', 2)] 586dce9dee355ef6df04dda8344b696620832c5b798136ab241afe848bea6052 6c17070a7cc724f8aeabc06f228aaa542e458657aa732c68e8cf5b8596647030 68586d5271419400acb3f0be0b1d40c75023ee33359a6de6643e7416d15ef5af`
`PRESENTATION_BODY_SHA A locked:5fa9077b2317703d0356178117f905a6f337a471a5e535def542f64a70a21782 css:a75e9a2c238cb5dd96cc744732d8d1755f88be3399416ae4d042c9662fbaaa2b js:1ca8b0a543a499e69ea86a00b1bf8cd3cae28200ae185151165d3136a7525534 page:c6d9e2fb3e03f6496f5eabc3b0236662e378e2b104a382ca861ce974108c0c91`

### New fault/control outputs (nonsecret)

`PARALLEL css js 200/200 a75e9a2c238cb5dd96cc744732d8d1755f88be3399416ae4d042c9662fbaaa2b 1ca8b0a543a499e69ea86a00b1bf8cd3cae28200ae185151165d3136a7525534 duplicate403`

`PARALLEL js css 200/200 1ca8b0a543a499e69ea86a00b1bf8cd3cae28200ae185151165d3136a7525534 a75e9a2c238cb5dd96cc744732d8d1755f88be3399416ae4d042c9662fbaaa2b duplicate403`

`EARLY_ASSETS {'page': 200, 'css': 200, 'js': 200} fail/stop/timeout False False False`

`EARLY_ASSETS {'page': 200, 'css': 403, 'js': 403} fail/stop/timeout True False False`

`EARLY_ASSETS {'page': 200, 'css': 403, 'js': 403} fail/stop/timeout False True False`

`EARLY_ASSETS {'page': 200, 'css': 0, 'js': 403} fail/stop/timeout False False True`

`LATE_PAIR stop positive_checks 1 wire_bytes 0 HOLD_NO_EFFECT`

`LATE_PAIR marker positive_checks 1 wire_bytes 0 HOLD_NO_EFFECT`

`LATE_PAIR token positive_checks 1 wire_bytes 0 HOLD_NO_EFFECT`

`LATE_PAIR closing positive_checks 1 wire_bytes 0 HOLD_NO_EFFECT`

`LATE_PAIR owner positive_checks 1 wire_bytes 0 HOLD_NO_EFFECT`

`LATE_PAIR expiry positive_checks 1 wire_bytes 0 HOLD_NO_EFFECT`

`LATE_PAIR asset positive_checks 1 wire_bytes 0 HOLD_NO_EFFECT`

## 6. Per-selector raw logs

Fiecare selector distinct, exit0, un test, AUDIT_DENIALS 0. Timp efectiv din log.

| Selector | Verdict | Elapsed s | Raw SHA256 |
|---|---|---:|---|
| `test_operator_import_rehearsal.BootstrapTests.test_01_alpha_real_bootstrap` | PASS | 0.279 | `1cbe7fd70f77c50caa6e8f2b2f05fa7bcf928d4193449477308d13fc4dbd7a46` |
| `test_operator_import_rehearsal.BootstrapTests.test_02_beta_real_bootstrap` | PASS | 0.281 | `9575d114d7dbf14dd7266b60586d6943a983f9b3ebc55571f7533f250c18dcc0` |
| `test_operator_import_rehearsal.BootstrapTests.test_03_bad_source_fails_closed` | PASS | 0.057 | `f72d49373332a27d3e3aff714f828dadd9db0f74aa8e7fdd23dd30bcc1e2a15f` |
| `test_operator_import_rehearsal.BootstrapTests.test_22_wrong_parent_preflight` | PASS | 0.003 | `4a680d2ad817a2e22ba61655ab80a5be04160ac9a6f51916c0ca555b47c7fba7` |
| `test_operator_import_rehearsal.BootstrapTests.test_23_invalid_no_plan_sticky` | PASS | 0.043 | `281a74c8a4f4d345dc956cdd7f7ddc6c542a5f990e77e1de573a5f302b914f04` |
| `test_operator_import_rehearsal.BootstrapTests.test_24_expired_plan_no_profile` | PASS | 0.001 | `7885f51b61f7ee2be8883bad70743d8c0cd21bcec950ef4206cddfcd03206a30` |
| `test_operator_import_rehearsal.RehearsalTests.test_04_alpha_socketless` | PASS | 0.533 | `6c7e3af83174776d81fe6fe1cf058472fe5f89eac32240c47f61900ad7a910df` |
| `test_operator_import_rehearsal.RehearsalTests.test_05_beta_socketless` | PASS | 0.571 | `b6ff5eb92f197166d6fa3a3ae02e425187c76321d72e45609dbdb084ecea64b4` |
| `test_operator_import_rehearsal.RehearsalTests.test_06_actual_link_loss` | PASS | 0.521 | `a52f0615100fabed68c8e496e8b180c357b63df1771b1df41ee18ccf2a5c93b6` |
| `test_operator_import_rehearsal.RehearsalTests.test_07_stop_and_no_confirm` | PASS | 0.358 | `e1ff07e20c07ae15642ec278c50f4cd90c092f38e93e893102e446d6e2ee161b` |
| `test_operator_import_rehearsal.RehearsalTests.test_08_marker_loss_sticky` | PASS | 0.387 | `b22f323ed9c83a9f6f15292abd950f38a85edf69b9e3fcf29a71450bad26707b` |
| `test_operator_import_rehearsal.RehearsalTests.test_12_pair_attempt_cap_no_reissue` | PASS | 0.407 | `b9f063146e5647001b9152359707e07729f2968a30cabb57b21db3be0bf0be24` |
| `test_operator_import_rehearsal.RehearsalTests.test_13_pair_race_one_actual_winner` | PASS | 0.323 | `235f6c05be1c7e38f34c9ec5aed5aab8d2f30166b9aa4764d3befb0393973fb6` |
| `test_operator_import_rehearsal.RehearsalTests.test_14_foreign_wrong_host_ordinary_zero_owner` | PASS | 0.458 | `679b6ac2e0af4dd9c999e5917e5fe127f8c7b4244384de75a8953a3c785bed53` |
| `test_operator_import_rehearsal.RehearsalTests.test_15_manual_cancel_host_shutdown_no_effect` | PASS | 0.452 | `f5b6a1ebcb70e204f971a3da03b5c3be85be1a429548a9256df48e37c49d78d2` |
| `test_operator_import_rehearsal.RehearsalTests.test_16_pair_wire_loss_no_reissue` | PASS | 0.359 | `b558ac59d4cb2f41a9a24f57645a2bc0378bbae74bc390ef4271b91e685b804b` |
| `test_operator_import_rehearsal.RehearsalTests.test_17_late_real_asset_read_failure` | PASS | 0.368 | `701c19b0b9c8babf6586a9f24cd14a88987cacccac162a44c6eedc5018ea40cf` |
| `test_operator_import_rehearsal.RehearsalTests.test_18_pre_served_no_c_or_ordinary` | PASS | 0.381 | `49d9b831634410ac9888c2721335d13e9aa88096db7e203ddeac0e394a56bb6a` |
| `test_operator_import_rehearsal.RehearsalTests.test_19_actual_source_read_marker_loss_sticky` | PASS | 0.463 | `3c1f3b05910f9a507fd7ce11a4d00b9ab8b46604a6765633219d7e91ca5caf2d` |
| `test_operator_import_rehearsal.RehearsalTests.test_20_late_enrolled_export_fence_no_serve` | PASS | 0.423 | `1cf41251a74671128eada109a1b8bb33d98ff148800bdc1d90c8a44b5e8b462a` |
| `test_operator_import_rehearsal.RehearsalTests.test_21_real_reserved_stop_parser` | PASS | 0.437 | `f977b71327dbf98ce71e8cd495a95a931287a0069c4a38c81ab46f3ad04dcfd8` |
| `test_operator_import_rehearsal.RehearsalTests.test_25_wrong_wire_before_owner` | PASS | 0.413 | `55d8d1b1a6e1ed443639c465d2152d3cfde4997ed52d95c2c4c71325804679bf` |
| `test_operator_import_rehearsal.RehearsalTests.test_26_stop_after_actual_pair_consume` | PASS | 0.385 | `04ab1bdffacce3237ba623bcafb6977a4111483517ac8a39a1799100f5142ecd` |
| `test_operator_import_rehearsal.RehearsalTests.test_27_enrolled_metadata_only_actual` | PASS | 0.377 | `cc482018262354f2e43ce010b9cff7ba08815ddd94155e6b2b88f76107f1eec5` |
| `test_operator_import_rehearsal.RehearsalTests.test_28_actual_same_bytes_asset_identity_drift` | PASS | 0.354 | `75d4e4e608ed632176cbbcb99b1faff6c3a0e144647156bf1a89e5bc411a0e19` |
| `test_operator_import_rehearsal.RehearsalTests.test_29_expired_challenge_actual_consumer` | PASS | 0.331 | `4ada67d5d123387c0b159facf4d84058e2a4f4b3345ca9f29d5d7cbaf9e16ebc` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f01_css_first_js_overlaps` | PASS | 0.377 | `2c44124dd9cefda13f50b41fa4b97bf468a535ad3467df0d4c6ae0971a69214d` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f01_js_first_css_overlaps` | PASS | 0.447 | `5003774be5c1cb1475b044ae6edb2d963f4f6a1b1a0ffe5be8d434a8a0d31b86` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f01_early_assets_wait_actual_page_return` | PASS | 0.340 | `3f1608ff6cbd7b622ffc90f3bef5ddab15370afcbbb96c448832e3f998acf078` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f01_early_assets_page_wire_loss` | PASS | 0.332 | `c0c1844b7838cf829d178a4b9a0aa53db822ba1349956bc26b1e9664c33133a8` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f01_early_assets_stop` | PASS | 0.353 | `b49a200d370ed5d7085d9d89564e57c53d19da2be30b3696b9de50bba4a2c8da` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f01_early_assets_timeout` | PASS | 1.361 | `a3ca010174c92786eeedcdc1acd3a7a31370b43a551beda03cb1b50f5bd32c1f` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f01_pair_not_before_both_assets` | PASS | 0.395 | `ac6cd01e2d7f6ad8a50083a9d591f4f8a647589c240c8c405f5f80e353c77a85` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f01_active_asset_marker_loss_sticky` | PASS | 0.395 | `0efbfc7398506a8febdbf20cdaa0f6f8aba68c42e1097df0a98c69999ca6c8cf` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f02_stop_at_final_wire_seam` | PASS | 0.357 | `1892019bc92a983855604e066fd4b9207ab644f9461091b6c6cbc548b51636e6` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f02_marker_restore_at_final_wire_seam` | PASS | 0.360 | `178954551c0502def64f6f4daf9acdfb999d549f78681e91441bc1244bc2cc28` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f02_token_rotation_at_final_wire_seam` | PASS | 0.366 | `6456e6668ad861720b556087cf0a967cf1b5f345104769f6236639e7d073fb5f` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f02_close_at_final_wire_seam` | PASS | 0.365 | `682debe755261f1c7c76846dd5436bceec31f43a9306fa3035e14f6774886fb3` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f02_owner_loss_at_final_wire_seam` | PASS | 0.351 | `86938e9e6c3db1241c37df04a5fc696a33995b9957c11bd6af23b1ff76e01662` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f02_expiry_at_final_wire_seam` | PASS | 0.308 | `aece8e8107e8f9ba48ac82daea1509d1e9dc1b9b02c16bac131ee41b282fb0a9` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f02_asset_loss_at_final_wire_seam` | PASS | 0.366 | `ac8c4381e10df59bcd4ff8ba83f867e56232d052bdafa9f3898011c5cf93206e` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f02_exact_lexical_constant_time` | PASS | 0.354 | `f15a95e14ba8f0a55e50efbb7beaf8ef111543f1eb5da22ae1707a86e515ca60` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f01_asset_wire_loss_blocks_pair` | PASS | 0.348 | `4e381aaf024169b4d17488f6f18462fcb9b51db8d7fa0074f77a5e2d4035c2bb` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f01_stale_locked_offer_never_becomes_served` | PASS | 0.374 | `c5e4ef67711ea517d9b9eb9f4683a88865c927e81619f2825b550420c1ebb56e` |
| `test_operator_import_rehearsal.ReleaseFenceTests.test_f02_legitimate_enrollment_interstice_no_fallback` | PASS | 0.364 | `5995ab2cb576b1d5eb1ef2ad2490ad44afafce04b90005ca46dc9c53b1204bb0` |
| `test_project_file_import_presentation.ImportPresentationTests.test_p01_alpha_actual_page_and_three_wires` | PASS | 0.204 | `ff2bc4130181de2a07340d5ce78ecdb32de7c3b1d24b04cf05dc3497b77d33f0` |
| `test_project_file_import_presentation.ImportPresentationTests.test_p02_beta_actual_page_and_three_wires` | PASS | 0.239 | `d4c6ee46ee0a8537bba5a12f5ced9eee1dc46eced96d23325d16d12ad4b251dd` |
| `test_project_file_import_presentation.ImportPresentationTests.test_p03_actual_link_loss_page_and_partial_read` | PASS | 0.214 | `16255ba6b5b36ae0e156915eb086aef49da6ca24615bf4c622c0823f9e01f5d8` |
| `test_project_file_import_presentation.ImportPresentationTests.test_p04_invalid_marker_orphan_and_mixed` | PASS | 0.249 | `ac53db8025a2a79572514a8e820d694b5186b8d0c4c6c36544e9fa053aa85787` |
| `test_project_file_import_presentation.ImportPresentationTests.test_p05_bad_proof_stop_token_and_current_phase` | PASS | 0.315 | `f30d173eca5963b65a32fa86b6f472cd93da3e47a7b303e48f55ac94401bb6b5` |
| `test_project_file_import_presentation.ImportPresentationTests.test_p06_current_observations_and_late_template_drift` | PASS | 0.253 | `215cabe83745e00adac16e92929435eef46668402c6d66c03b9172dcf3878be2` |
| `test_project_file_tree_presentation.FileTreePresentationTests.test_p01_actual_page_and_three_http_bodies` | PASS | 0.370 | `6608c2f2eb785dd28beea050973dd4de2e07c377f4bab816407e36eb54b6089d` |
| `test_project_file_tree_presentation.FileTreePresentationTests.test_p02_actual_beta_page_and_body` | PASS | 0.259 | `4ff4b7c98c7eca2ab13361f28d9d9157a9c5c1217efbd15663a846deef694eae` |
| `test_project_file_tree_presentation.FileTreePresentationTests.test_p03_absent_orphan_no_root_slot` | PASS | 0.286 | `9ad6d7b6551ced13c67646f889a841204925fdea35e55f2c5865d411c94419a8` |
| `test_project_file_tree_presentation.FileTreePresentationTests.test_p04_removed_and_replaced_sticky` | PASS | 0.323 | `e0d1f9fcc6a1f4c74c38b5fd111fd36e5c2563f05052e4a3891f3dec961801e6` |
| `test_project_file_tree_presentation.FileTreePresentationTests.test_p05_owner_token_stop_and_mixed` | PASS | 0.461 | `b3926eba0616c7842029acc5c88078e096927550cb458b8e73def1d5e167f848` |
| `test_project_file_tree_presentation.FileTreePresentationTests.test_p06_late_owner_observation_drift` | PASS | 0.216 | `1c7cb104d76449a4cd9169c55767ba6a6b7842200e2ac1e7a325d2fd8b7e7b3d` |
| `test_project_file_text_preview_presentation.TextPresentationTests.test_p01_alpha_actual_page_and_text` | PASS | 0.418 | `61508194490d1c821998a903c38b878018de0b1f6aae483f999cdb80f89eabf9` |
| `test_project_file_text_preview_presentation.TextPresentationTests.test_p02_beta_actual_page_and_text` | PASS | 0.237 | `3ed2db15abfb05603d8885287b9b3b6415e57aa8e6c1fb179a4f4f5d8c483434` |
| `test_project_file_text_preview_presentation.TextPresentationTests.test_p03_limit_actual_page_and_text` | PASS | 0.320 | `0d81d221a3febbca0022d2591d492e0c57471fd01d74f6ae76f13292ec461705` |
| `test_project_file_text_preview_presentation.TextPresentationTests.test_p04_no_binding_or_orphan_and_no_root` | PASS | 0.254 | `91e4cfb1e36fe3429e49b355c479e040bdb1867f4eb67383c23147963b14b310` |
| `test_project_file_text_preview_presentation.TextPresentationTests.test_p05_removed_or_replaced_sticky` | PASS | 0.420 | `3fcd66ab33ec09cbb187d74b16acc4a3534506aec6a7b43386e7949ad8daa7bd` |
| `test_project_file_text_preview_presentation.TextPresentationTests.test_p06_current_owner_pairing_stop_and_mixed` | PASS | 0.807 | `81b72d65adafebbf4893d27c44dc0d7a722b2644c95cdb94751a25d025ec50a3` |
| `test_project_file_text_preview_presentation.TextPresentationTests.test_p07_post_construction_drift` | PASS | 0.472 | `21860fce80abb870f88cd0d5105d23183478862aaf706a27818b86d01a8d8bcb` |
| `test_project_file_import_http.ImportHTTPTests.test_c01_alpha_actual` | PASS | 0.192 | `6ac09f103a941c17d76d8525f67f0f2e5a516abdeb094952ceb382a1636559b5` |
| `test_project_file_import_http.ImportHTTPTests.test_c02_beta_actual` | PASS | 0.226 | `eba25380bfb6d464b76220db6ac93c139c3e94d0ea79af877e87df43fc7fec99` |
| `test_project_file_import_http.ImportHTTPTests.test_c03_scope_and_framing_before_io` | PASS | 0.081 | `209c68459ee4b2966cfa6180b64cbcde271f6f3dda34fb39f4a0fe0f20cb2d62` |
| `test_project_file_import_http.ImportHTTPTests.test_c04_sticky_orphan_and_mixed_no_fallback` | PASS | 0.153 | `331bacf5d145095eba923686653b6320100662aab8b273abca5eeaf1aab1d053` |
| `test_project_file_import_http.ImportHTTPTests.test_c05_direct_core_and_reentrant_denial` | PASS | 0.168 | `7181da6a05adb82560ca75779b9c9bab2e9839c8ff61c553ef7058ee13c7b277` |
| `test_project_file_import_http.ImportHTTPTests.test_c06_actual_link_then_raise_and_manual_partial` | PASS | 0.150 | `dcf3bdc8bd4b1e6ccc8db34ee7762d98acc0b5f7624b280d4fd184e282954eac` |
| `test_project_file_import_http.ImportHTTPTests.test_c07_token_or_owner_loss_after_real_source_read` | PASS | 0.273 | `0da6026493080deb0e8fe9c3ee0cc43607cf313d781e229e99871e923c0f737f` |
| `test_project_file_import_http.ImportHTTPTests.test_c08_postcommit_export_or_late_token_loss_no_replay` | PASS | 0.389 | `aec0152d635e1c392ecdcf1224b515e51946f1f7c276cb1a253c20c420135ff3` |
| `test_project_file_import_http.ImportHTTPTests.test_c09_wire_failure_no_second_response` | PASS | 0.141 | `8fb8c02103c59ec1534813227bd1ca9b258fb4b29a8b89c35c091fdb55d948bc` |
| `test_project_file_import_http.ImportHTTPTests.test_c10_a2_release_loss_no_replay` | PASS | 0.199 | `89a8f915868781e5b63588aa1650992433750832322777f6d33a63c246316200` |
| `test_project_file_import_http.ImportHTTPTests.test_c11_preview_release_loss_blocks_consent` | PASS | 0.091 | `10cfb60b17a21dd00adf04ec134639f28b18853e5226949bf5f8c7a503dff3a7` |
| `test_project_file_import_http.ImportHTTPTests.test_c12_definite_collision_and_actual_eexist` | PASS | 0.254 | `d01991b6b6e96e7a15f79dfd366302dde741beb67b334fa687957088d5854816` |
| `test_project_file_import_http.ImportHTTPTests.test_c13_checked_exit_loss_before_and_after_publication` | PASS | 0.229 | `125cd88015ae09d9ca3096fcaf3118e292b5b3c53208f5246d9791569f964c6c` |
| `test_project_file_import_http.ImportHTTPTests.test_c14_actual_stop_and_private_isolation` | PASS | 0.103 | `9d9351f13b29afbf1c60340ac0f12df5c6fb94ee49b83316785d83d7d104b064` |
| `test_project_file_import_http.ImportHTTPTests.test_c15_short_body_and_wrong_method` | PASS | 0.227 | `fe0a1b8a62b0346fe1d98d7edb26f15cb8602b8f2935db561477a981ba1c83d2` |
| `test_project_file_import_http.ImportHTTPTests.test_c16_late_final_physical_token_loss_before_link` | PASS | 0.143 | `b95b5191a320ef555c066777fa24c0161f4ae7d0dff6a4fef0a33d0f12e09333` |
| `test_project_file_import_http.ImportHTTPTests.test_c17_direct_a2_denied_and_post_export_inode_drift` | PASS | 0.212 | `ddef77c0d7fef0256adadb1b8ad0e3c053db642a6b2c2ef606c3d02e772c9ff9` |
| `test_project_file_import_fixture.ImportTests.test_i01_alpha_root` | PASS | 0.107 | `8370a4ea6d021deb01b64fa1008213bd1fe376f0455c771fa710226185a4aa09` |
| `test_project_file_import_fixture.ImportTests.test_i02_beta_subdirectory` | PASS | 0.118 | `2af66a5e7bb16fd4f84eccc7daaf337baee116ffbb30acca11387027c34e5e22` |
| `test_project_file_import_fixture.ImportTests.test_i03_exact_size_one_and_64k` | PASS | 0.207 | `4d34a356d0982859bf82e19d2cdb4a1bc29a2999cea88259b746ac2f3d1812ba` |
| `test_project_file_import_fixture.ImportTests.test_i04_exact_capacity_127_to_128` | PASS | 0.157 | `4bea94eed08e01de6c52cf823ce19c9199b91dd1ededb809a785fbb361788821` |
| `test_project_file_import_fixture.ImportTests.test_i05_bounds_before_owner_or_content` | PASS | 0.242 | `c5abc612b995475813c7b17c6ea10121b8e4f5334c96062c75d13f59aadccc77` |
| `test_project_file_import_fixture.ImportTests.test_i06_invalid_content_digest_and_dummy_guard_no_publication` | PASS | 0.492 | `636a29d5028cb569f4a435e9e02a2af6eb84905b217fa64bca5ba352e7b1123c` |
| `test_project_file_import_fixture.ImportTests.test_i07_scope_and_confirmation_before_owner_io` | PASS | 0.067 | `66a50c25624ee164501806c90246b1cf0497b111ffc095eba8a1a4496a670415` |
| `test_project_file_import_fixture.ImportTests.test_i08_collision_case_alias_symlink_fifo_hardlink` | PASS | 0.337 | `1aa57a4fff87f4737aa322a313a5a24f1151ba871d666a74901d9db3db7463ce` |
| `test_project_file_import_fixture.ImportTests.test_i09_stage_and_root_late_replacement` | PASS | 0.267 | `55702b08ba84af7768569d36056928a0d823695544680890dc8e6f3237fa007d` |
| `test_project_file_import_fixture.ImportTests.test_i10_unbound_guard_stop_expiry_and_reentry` | PASS | 0.227 | `e0245d77720bd54844692216283a0c3fb130b1294fac35025153eaa7ff09a573` |
| `test_project_file_import_fixture.ImportTests.test_i11_short_io_and_zero_write_cleanup` | PASS | 0.210 | `9f9b033f35a00a2a3399c1044e66c9157a96cc5a2972029af49ea94fd8dfc06f` |
| `test_project_file_import_fixture.ImportTests.test_i12_actual_link_then_raise_and_no_replay` | PASS | 0.087 | `d1ae6c8be8ed6b5d61538d39406af0744ac961d947de5639ebd50e210552299a` |
| `test_project_file_import_fixture.ImportTests.test_i13_actual_eexist_competitor_untouched` | PASS | 0.105 | `da804a71985b0ab67178b8252ac0fe8882508ce63ee8f936edc022acaa26bf85` |
| `test_project_file_import_fixture.ImportTests.test_i14_late_stop_owner_alias_and_c3_loss` | PASS | 0.433 | `c92693c8c28b2c579db8dd5eabbd1c715224c2313837dd8e1f97b8a399eb48f5` |
| `test_project_file_import_fixture.ImportTests.test_i15_actual_unlink_loss_and_close_loss` | PASS | 0.206 | `dac8e0ef2ddafc280384c2f8e442deadf8f2b8909619b8281aaa5151b1cf89f2` |
| `test_project_file_import_fixture.ImportTests.test_i16_actual_prelink_sync_and_checked_exit_fault` | PASS | 0.207 | `dfe1e00def0bd11a8526d1d428c61580b077355154724eb71ce444c09414bece` |
| `test_project_file_import_fixture.ImportTests.test_i17_invalid_intake_names_and_permissions_before_content` | PASS | 0.387 | `9c87f89bc81aeff9d6fadeff705b34ea42cbb6227630c5102d3e1c7062c6772b` |
| `test_project_file_import_fixture.ImportTests.test_i18_independent_proof_and_mixed_registry_denial` | PASS | 0.308 | `707a2f38a0c7869020cf09fa163de95d8f643dca83d057e6672d1a324e8b1115` |
| `test_project_file_import_fixture.ImportTests.test_i19_actual_stat_open_replacement_before_any_byte` | PASS | 0.153 | `1013cef41364b2eb3db8b7e529c7e5a664460b24bfaa4cd073664a92fac84217` |
| `test_project_file_import_fixture.ImportTests.test_i20_actual_stage_substitution_never_unlink_foreign` | PASS | 0.087 | `c5a78dbf7330112eff2f765edbe5fd203270d16bd3fa75289be157773fb21a42` |
| `test_project_file_import_fixture.ImportTests.test_i21_stop_prelink_and_preview_close_loss` | PASS | 0.161 | `18067f682f87c6477a4451f12c65ce0ff15ba6ef50c16d9d00b57e9440d75859` |
| `test_project_file_import_fixture.ImportTests.test_i22_unsupported_primitive_and_ambiguous_link_failure` | PASS | 0.150 | `e523b013395bd036bbd0efb9d56374837d7deb43faa6d20bcc16a04dcba08527` |
| `test_project_file_import_fixture.ImportTests.test_i23_registry_32_fresh_pins_no_eviction` | PASS | 1.522 | `e363e78fb3fc935dbd74931ba132f22e62ee19a647db84e6d8baffe57f1da9f3` |
| `test_project_file_import_fixture.ImportTests.test_i24_final_receipt_tamper_no_positive` | PASS | 0.096 | `e6983b3311edb77255182a19f7943326ecdf35d553a89f5698f90e93bd3c8be2` |
| `test_project_file_import_fixture.ImportTests.test_i25_previously_used_detached_text_pin_cannot_adopt` | PASS | 0.060 | `15a0569bbc8f2db94c930c321c71c5472454e9c7899171bfd8bee416837b557b` |
| `test_project_file_import_fixture.ImportTests.test_i26_actual_source_read_owner_loss_f01` | PASS | 0.101 | `5111f6e7e23fabe6d5e7b4c671d6546985b8ac377b94cc14ba042a37d2ad2b6a` |
| `test_project_file_import_fixture.ImportTests.test_i27_transient_owner_loss_sticky` | PASS | 0.475 | `c752bd916ee2e107884be2febd45fa458584cc619945206ed05b80a1c0b5d623` |
| `test_project_file_import_fixture.ImportTests.test_i28_verified_stage_owner_or_consent_loss_retains` | PASS | 0.163 | `f70c376c001934427026afe16bcc0745b3982cde4f84b35f72699fc066abc633` |
| `test_project_file_import_fixture.ImportTests.test_i29_known_refusal_and_verified_cleanup_still_hold` | PASS | 0.331 | `8bfa7b21dca38eb53729464a01c94f7d09d5125064130af5ab88c728831ed213` |
| `test_project_file_import_fixture.ImportTests.test_i30_callback_free_finish_rejects_late_metadata_drift` | PASS | 0.418 | `153a40d31e4718b6485fa24bcadd316f4331b45aa1c602eb2766f47ba83937f6` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r01_alpha_complete_observed` | PASS | 0.125 | `85e30979bb1a89b93d7e942bb3b9fef0338bc7d2edb2e134ce9386f43f078d73` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r02_beta_and_max_bound` | PASS | 0.454 | `5ad3f6767725cac4be4f31bd5a59e8491b6097c6f967ae74e350bdc13d9f1554` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r03_expired_original_consent_not_read_authority` | PASS | 2.105 | `49a29ecb12d5c0cf7377709b69e038350bae0a420bf29fec9e74be9ed9ddbb57` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r04_source_only_f01_observation` | PASS | 0.087 | `929944308a98198518327e3f37bc7e7bae69dd95504629f2c690e3a4d8c3f4a2` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r05_stage_retained_on_owner_or_consent_loss` | PASS | 0.219 | `865ce14c406e8916538e417e91754bd05e31aad76fb0f8293cbbf0f63d17eb85` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r06_actual_link_then_raise_partial` | PASS | 0.113 | `ad14747076a177de8554459ba780ce6bec66432bcf55c74654f47c6a8ac29c04` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r07_final_checked_exit_or_close_loss_is_observation_only` | PASS | 0.338 | `397ec4ed287c7fbe4e6ae745358fa2d6a2785faf95582cc79765b2c958153495` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r08_definite_prepublication_cleanup_and_refusal` | PASS | 0.270 | `01c87cd88ae6b73e2612b960478c879aec2c935b9d476cb3937b3b5737b06259` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r09_eexist_or_missing_attempt_is_unknown` | PASS | 0.246 | `0d04bf22d415be293fa42f52458139a64f3c6ea32e34fe19dee022e82002792c` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r10_scope_forged_and_expired_before_callbacks` | PASS | 0.160 | `72e4ff4ba28cb535e893d074d2dd6aa6b98e1e869a1749509ec2f4a3d21c159e` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r11_reentry_and_one_use` | PASS | 0.209 | `bd45aa932e2224095bb268f7c3de1a25508f21257975f096f2c1f3f1cdf0792d` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r12_owner_stop_anchor_or_pin_loss_denied` | PASS | 0.898 | `d56383b8de52200d22e3d27537dd454bf3f22538c4a21897bf8cf94ed3e0ce36` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r13_same_hash_replacement_extra_alias_and_root_drift` | PASS | 0.780 | `0b65e8f3047f6698cf68cf40b25471fa58f1ecfbd890e5562c500b1f9d73ede6` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r14_late_actual_read_owner_guard_or_bytes_loss` | PASS | 0.579 | `a6c793bf67fb9e7ed689a357bde210285cee198c16d53605f97a66572918e21b` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r15_checked_exit_and_actual_close_loss_no_success` | PASS | 0.421 | `fa1a3864194b1c08fe0c7b8c022147bbcb677300330a2bf6b54bb6570fec1517` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r16_disposed_witness_no_adoption` | PASS | 0.157 | `85e85c1aff3cdaddd3c01c543408a80bd9fdda2d6f203ff0345434d1f87fda25` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r17_actual_partial_alias_disappears_after_permit` | PASS | 0.140 | `aa09c65a4249ab3de76a0e83b78e2dee30889a066fd749ec7aab63448fa4b336` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r18_registered_expired_read_permit_no_callbacks` | PASS | 0.240 | `aafdb114c67a1d39193f0d02babfa3a293bceed2331f877e3e9878224b4c7cc2` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r19_guard_export_and_final_metadata_loss` | PASS | 0.353 | `5dcdba8395dbdfb4117e6bf28d8f28ccb67127657c2ee4670ae2549365b83c02` |
| `test_project_file_import_reconciliation.ReconciliationTests.test_r20_registry_bound_no_eviction_and_disposal_only` | PASS | 4.185 | `2f25506fce80385d0fb55dbc340cede834252cfdeab276e5c08d44fc07a9d8bc` |
| `test_project_file_tree_fixture.FileTreeTests.test_01_actual_two_projects_root_child_empty_no_content` | PASS | 0.116 | `55fc7209e87c20aa0c86b39936d34790b865145ca8b1a2d599fda8239d6593b9` |
| `test_project_file_tree_fixture.FileTreeTests.test_02_foreign_and_unapproved_before_owner_root_io` | PASS | 0.057 | `854fa7ae23035879f9ab298991b35de2bc5167854458dc38b147e6e9d24f5ee5` |
| `test_project_file_tree_fixture.FileTreeTests.test_03_path_tokens` | PASS | 0.070 | `3cf3103eb06aad7e8d39d83203340d95249ba7c2d99eb21edb8743922aaa9ed6` |
| `test_project_file_tree_fixture.FileTreeTests.test_04_bad_names_case_and_hidden` | PASS | 0.556 | `52bc536191f04141ebbec28d7dc238ccfbc30d06a01c27b7deebd47ee1e7a90b` |
| `test_project_file_tree_fixture.FileTreeTests.test_05_symlink_hardlink_fifo_no_content_open` | PASS | 0.150 | `f5cd8c4d3ed8863681a67077a4b0eb12fe869a685ed3896ae8a1e38aa2a8ad94` |
| `test_project_file_tree_fixture.FileTreeTests.test_06_exact_128` | PASS | 0.119 | `70b43fa8a9f76eff2aefe1d7389f236196b09d0ca1549e6809999b11d312b566` |
| `test_project_file_tree_fixture.FileTreeTests.test_07_129_hold` | PASS | 0.077 | `6debb0280d0854119f2c4876751a2bc2959f8553b6671bbd54a7e086399e13e9` |
| `test_project_file_tree_fixture.FileTreeTests.test_08_root_and_subdir_replacement` | PASS | 0.139 | `980fe6b738aeebbe15db08be42207b7917f6a71ff4da9f017d8fda92525d1534` |
| `test_project_file_tree_fixture.FileTreeTests.test_09_late_drift_during_enum` | PASS | 0.226 | `466f6502e85b208d381b95a77b414ae2bb2a64824f328db4a42a69ef8de28614` |
| `test_project_file_tree_fixture.FileTreeTests.test_10_owner_stop_and_mixed` | PASS | 0.067 | `7d0890de95758838a1e210efa7717b42a0377558a0eae05a1443e2e08c11a413` |
| `test_project_file_tree_fixture.FileTreeTests.test_11_late_owner_stop_export` | PASS | 0.241 | `b5d7fddf6a111fa40500ae9a76c82056976a600540ae84bcc755dac7bb85e66a` |
| `test_project_file_tree_fixture.FileTreeTests.test_12_checked_exit_loss_before_and_after_enumeration` | PASS | 0.180 | `76aebfe36f2ad96cafc3d1979f18389fb66a3fa52123500dbaa6418f8e8b0d76` |
| `test_project_file_tree_fixture.FileTreeTests.test_13_stale_revision_pair_and_root_proof` | PASS | 0.168 | `0f61313bf51b70281468215b9d83f52e8b40e2bfc37e42a3e1616afacdaad15c` |
| `test_project_file_tree_fixture.FileTreeTests.test_14_late_same_bytes_inode_and_stop_marker` | PASS | 0.149 | `c2fb792132b7fc46462e520a3f5fee6ad51c05a74fc93a735da41edb896ad3d0` |
| `test_project_file_tree_fixture.FileTreeTests.test_15_owner_observation_anchor_and_unbound_guard` | PASS | 0.064 | `d53f72d70a48a35da00e6f74c0f6748ef9d3567cde05cd0abcdf60f72ddf1074` |
| `test_project_file_tree_fixture.FileTreeTests.test_16_root_and_child_symlink_and_wrong_identity` | PASS | 0.170 | `76934525f95525e3a2812e41fe629ec935f10aca3e1837e8619794c4ba19544a` |
| `test_project_file_tree_fixture.FileTreeTests.test_17_orphan_isolation_and_forged_profile_no_marker_io` | PASS | 0.050 | `c8b07cbcbcf31fe2637f9cdfd77d25857b3b246e5951e54ef4395307df7539e4` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t01_actual_alpha_root_and_subdir_literal_text` | PASS | 0.165 | `b592f7c69aee3cbe2968a577fcc3306f42ef06af3d8dfbebf7d14ef8e6e6863f` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t02_actual_independent_beta` | PASS | 0.070 | `a193280923ae92adfff20ef4d818cc9a357f321c367ef87edc23fc32e1f95f44` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t03_foreign_and_directory_permission_alone_before_owner_io` | PASS | 0.047 | `eab7b511de8b6d8ebdce3cd43284131455d1584b4f52445ca70072ddaaf6105c` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t04_exact_64k_and_plus_one_empty` | PASS | 0.147 | `93107186cae5420ad6cc178c8e80b61204670cc9d576544990781c6ee9574f2e` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t05_invalid_utf8_bom_nul_and_control_actual_read` | PASS | 0.385 | `c8fa636130f54eddc9dad787a42307a6bc3083e3f3cdb2e40d1aebaabe149073` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t06_unsupported_names_paths_extensions_before_io` | PASS | 0.046 | `d9ca6f83edaec38837e2fb748da96ea6f12db278bc8a3e5f1ab152279889a274` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t07_symlink_hardlink_fifo_and_alias_preopen` | PASS | 0.306 | `a1fc27100d3abdc1f293c65a29edf9b78eb71bb77364b650ed5263ed3d4c8e53` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t08_replaced_same_bytes_mode_size_and_digest` | PASS | 0.236 | `cabe3995fabc18053fdeeac7fbfb014fdfa5da44367d7ec6dfe32b98316e1926` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t09_root_parent_replacement_before_open` | PASS | 0.103 | `dc16bee7c5857c6afb4d17642a910ba08cdb5b0e08cdf6ea3bc86bf050972746` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t10_late_drift_during_actual_read` | PASS | 0.192 | `d6e9b5ee4651d6ba60eb88bbd3380ee884aef7dcbb10ccc4857c62ad51aea27a` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t11_late_actual_export_drift_owner_stop_session` | PASS | 0.616 | `0c34d17b6edb53fc10777114399660d2d2fc26095d954d5af85fb0fbb35e2f0b` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t12_actual_checked_exit_loss_before_after_read` | PASS | 0.100 | `dfeda335a38d0ec0cdb6e54dfb171684853807e3061e2d1a25bae5ffbab2eaaf` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t13_leaf_and_parent_close_loss` | PASS | 0.137 | `2b45f56e4e576fee163de2a135cca5af38204fdf037c51a359ef0c90bcf7640a` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t14_dummy_secret_guard_unbound_and_stop` | PASS | 0.166 | `6c854c140710ff4ab5ef301bb0d358ff60eb87c7b24a1e30e4e279d5c663f10b` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t15_wrong_observations_and_marker_modes` | PASS | 0.055 | `40c462bf360d9ec28e60195cf79393d04f6bd54b783eb8cdaca6e28704855e6b` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t16_actual_poststat_replacement_before_fstat_no_content` | PASS | 0.108 | `657e17e7a9039f0d670fc62dc5b003cffc7205439b78a061dba8530ed90939c1` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t17_alias_count_cap_and_short_syscalls` | PASS | 0.177 | `57c9857aabfb5c1897494ea2dbd04b84e8dbe4ffbfa0a971706399a4c17fd08a` |
| `test_project_file_text_preview_fixture.TextPreviewTests.test_t18_name_guard_drift_before_root_and_close_content_drift` | PASS | 0.129 | `1a868d2f5e72e17ce604fb625bcbf375864f14f70995de6354ca2a922fad498d` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h01_actual_get_root_child_empty_same_descriptors` | PASS | 0.204 | `657915de4837f93876663c8065e210ed3010750b42b9df3c905194217fa3e243` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h02_peer_scope_before_owner_and_fresh_peer` | PASS | 0.216 | `1f7842f205ddcb97e8bc7f0481208845c7cc15f86e96c7e4d806e2ee43a380c9` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h03_auth_route_and_framing_before_io` | PASS | 0.211 | `7cff908afb3536c4127ceb1f7189a6a0d56cf9252b55298af937d053f5687d03` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h04_binding_replacement_orphan_and_mixed` | PASS | 0.268 | `17058084e49c9b9f04aa516a04c5d8665fe1ad677b0251e7a65a7b646e4afc2c` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h05_128_and_129` | PASS | 0.241 | `7064b2933c380ed5035e6836a61484864843fa896fc0697572ee48c77bb2b08b` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h06_actual_export_late_inode_root_child_drift` | PASS | 0.279 | `2b037d96d6c172217d6ce1da3ed28b506645d85679ad9d2c2dcee67c5a39b55d` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h07_actual_export_session_owner_stop_marker_drift` | PASS | 0.612 | `19f96a73753265233b6819857dd028e133e2b9d5ffbdd12ac28b673ad5671f32` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h08_actual_export_denial_and_final_reader_exit` | PASS | 0.234 | `1b4bf8047783b8920e2d692e4186f244ec59cd18602b4262554412963146581a` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h09_forged_entry_candidate_cannot_release` | PASS | 0.266 | `5a4c5d8b46d33734ac3354573801c616c2088e0c572fdae8adefe87ed2f561b3` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h10_wire_and_cleanup_loss_no_second_response` | PASS | 0.257 | `fdd77aa09e01c92df2316ac6f1fb069baf40e99f112fdc99fb5f807d3a7b1970` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h11_release_once_and_after_exit_denied` | PASS | 0.085 | `218fd4f690b2ac1923536ef7b83352c3b47d506dd6bd50894e799caf0cfff7f5` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h12_stop_before_io_and_orphan_c_exclusion` | PASS | 0.223 | `52ff2a1fcc7d5b3643fce1189b3a27de065a59c7b1e4545fc21e6b879b8a1fcd` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h13_invalid_independent_binding_before_owner` | PASS | 0.072 | `9f36cfbf52f0bb5a1c4a1c578aa6c3e9f1181856121e1f6886856e9e03c3c2e2` |
| `test_project_file_tree_http.FileTreeHTTPTests.test_h14_entry_drift_after_final_scan_before_wire` | PASS | 0.232 | `96164f25bbb25f47e029de1b3c72895825066762ebdd171ffa485921c6366206` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x01_alpha_root` | PASS | 0.253 | `93eacf59234e0b63a57a1d39caa79c10154d8fa61406cb09c80f00b000cf5436` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x02_alpha_sub` | PASS | 0.200 | `44dc711faee7b3f55baad38a451e66ec79b62f0195c5029664c7b9f83d628aa5` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x03_beta` | PASS | 0.208 | `925681b53ace316c126c9452fb5faf9c8f490a7db589a56b23eb61eabbd7ae02` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x04_exact_limit_worst_escaping` | PASS | 0.237 | `f76a667ea0a6d59ce7539a5637723c88ca56321ac0fe28a04cd0b30e6c468a80` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x05_plus_one_and_directory_only` | PASS | 0.316 | `68a83b7dd72b6d8a492e1ea0ff59c6092a9544e3238624b7d96ad3551cee611b` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x06_scope_route_auth_before_owner` | PASS | 0.204 | `7fabcdc08875edefa103a5300b647a044bfd2f5739271fa583f18ee65ac0f7c9` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x07_sticky_binding_and_detached_denial` | PASS | 0.435 | `1e3b03eb62bdf5530e8aa373712b23a45028ebcc79df798679a3388295b3a332` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x08_actual_export_late_owner_stop_token_anchor` | PASS | 0.943 | `c16676bb1a6835b3dc7afc41b30cb250f008b4d6001ed5d3b293da5066fa1e7c` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x09_export_denial_and_checked_exit` | PASS | 0.255 | `610d9fc1d77898af7dc14c6e25f7d1fc3129ceee3a3569fbe6e59c4304123340` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x10_forged_candidate_and_once_only_release` | PASS | 0.288 | `ec257627518223adbd5a3496a61b8563ab84358e7ea54a57126b08d57c038914` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x11_wire_or_close_loss_no_replay` | PASS | 0.395 | `52c576a404de63e87bac7ac94a21882b3c21ce77be0dbe6404b9241cd2c22846` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x12_unsafe_content_and_guard` | PASS | 0.505 | `b55b941f8bbc649a46ec4ed95a2b79caa9255d0f734a7ebb50ab4d687f633b51` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x13_wrong_binding_preflight` | PASS | 0.088 | `2ed6ec802c04060ccf175428fb7bda6507e8c9930cfd4571a184921bcc70b5c5` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x14_three_distinct_slots_same_registered_directory` | PASS | 0.221 | `0c6834b25073cf71af3167f0c619d4b9e61e96a9f17d4a0725089d39de04165c` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x15_late_final_alias_drift_and_session_secret` | PASS | 0.225 | `3fc8e4c04ab39264d32c87201d4ee17a44583d56dc2e7bce4379322035933664` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x16_removed_on_metadata_route_stays_denied` | PASS | 0.173 | `cfa8971f5bde36b101cced968a9babad4766ab5c36b9c8cd7249692762d8ca02` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x17_stop_handoff_and_replaced_approval_before_content` | PASS | 0.387 | `8c01a274d8131c396cfafab2d5237576f7d4f59c8584616d08fc439c119ac3bc` |
| `test_project_file_text_preview_http.TextHTTPTests.test_x18_duplicate_names_and_oversized_forged_result` | PASS | 0.218 | `3dbe749dde7c224e74107cdd8d9aa8791fa2c0527c250777d2dbaed9f6274e88` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_exact_project_inventory_and_detail_no_root_metadata` | PASS | 0.237 | `e42f2d3804db402b85d384c3b546d3d438705500ce018fde3723e679a6b1ade0` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_exact_conversation_inventory_scoped_duplicate_names_and_empty` | PASS | 0.262 | `2815887a38496a25de9182c6a3039c2fd5a8ffdbf09fd3585e4c08e80a4bbd2e` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_exact_selected_messages_no_draft_read_or_foreign_data` | PASS | 0.245 | `d281362d79b372f6294242c7476db37501f570b3adad95b108a2c8d83dfca4b5` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_not_found_same_fixed_body_for_wrong_project_unknown_conversation_and_project` | PASS | 0.284 | `695091ffb3bd7f5c7d168cdc09e86ed30add18b58f7f06e8e98f145cc480fe39` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_missing_root_status_and_scoped_hold_no_content_or_foreign_root_oracle` | PASS | 0.268 | `5b660db48386797ada80fff7eab96defa0ee07fcd3b5ff213e5eee6b337b1a4c` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_root_verifier_exception_sanitized_no_echo` | PASS | 0.275 | `d3b34203eb21005469d1fbafd43a266dcffc29561363c527afa1809bdf04b5a3` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_default_off_and_untrusted_injection_no_database_access` | PASS | 0.216 | `78aa207f0bfa2c933fb7ccc92ee3dfeaeec4acfbf51adaaf3647dc9eb5f0adf3` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_unbounded_mode2_and_mode1_rejected_before_projection` | PASS | 0.113 | `e3e4b9bc6ea34bba311ce41f41d7421834c77ee50bc786e228e5a77f1eb89670` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_poisoned_binding_denies` | PASS | 0.214 | `9f785f0e9d96b95473453c0ebc488687d1cc841a1454a6d31dad57464e95682f` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_invalid_missing_duplicate_tokens_refused_before_any_fixture_call` | PASS | 0.221 | `93d3dc692241caf99b688604df9c63c7181e4fac08ff552b4e5172518017e0d7` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_host_origin_fetch_site_and_ambiguous_headers_rejected` | PASS | 0.243 | `3de72c925e908ef65123f69f943c506b2f52800ef03a3857bf9d7cabd5bd5df3` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_exact_route_allowlist_no_encoding_queries_or_extra_routes` | PASS | 0.209 | `b85533604837ba37d35fb9005d90d6e0a93196ebd28227aecc86720308a38b32` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_get_body_transfer_encoding_and_post_denied_without_mutation` | PASS | 0.223 | `95a7860598d9ea0e02bf40aa60f89f3c5206700a306b4061db0e4e9b2c71fc04` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_exact_encoded_256k_cap_and_overflow_no_partial_response` | PASS | 0.281 | `7c3ebb19234ba83db331269901c31b4dcb9e14d713bb52c798d782f7360b1cbc` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_actual_export_boundary_called_with_exact_bytes_and_token_refusal` | PASS | 0.270 | `4ccac1bdce78d35cd3fc6639635b3e7572c1d5b86d7ef42644e0569712f718e2` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_reads_keep_anchor_exact_db_rows_and_ledger_no_mutation` | PASS | 0.279 | `a6603d495690697d1894d1cc9d176e9c7e5a528eaf3ad6184a088cb7c74facf7` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_anchor_tamper_fixed_hold_no_data_and_no_repair` | PASS | 0.223 | `c19ad4c76b524e2cd8e32ec90d69540080a6b8c6d3f50a5cc47c33e7657572b0` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_pairing_stop_latch_and_globals_unchanged` | PASS | 0.248 | `fd46a232676476a66d9ea10ba4998611eb0817d85fb4f7a9bc4d6dd6941fb0d6` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_owner_lock_loss_checked_before_read_and_no_other_store` | PASS | 0.215 | `de9b1ddc6d97f906cee44e794a25f37cbed9ce8a80db1cacc61848dca1e4fe55` |
| `test_project_read_only_http.ProjectReadOnlyTests.test_protected_read_exit_failure_no_success_bytes_or_repair` | PASS | 0.259 | `d4dedf8401820c8ee29e3e5c251652f7529644c9adb98c3eb52e56468a4b3812` |
| `test_project_fixture_draft_http.DraftTests.test_selected_save_reopen_empty_and_unchanged_old_projection` | PASS | 0.309 | `7dfffb7a0c23cebdc567e8af4054a385e1693a3beb1df6935c54e4403b0866d5` |
| `test_project_fixture_draft_http.DraftTests.test_wrong_pair_and_stale_before_content_or_root` | PASS | 0.276 | `c392c06fe41d05d6c734e1ba56e61a75236d9c5425871827c83cc126f8df5357` |
| `test_project_fixture_draft_http.DraftTests.test_strict_json_bounded_maximum_and_empty` | PASS | 0.259 | `ab7e46b14f7e1ca98b67dc4afde07e8805393debc94e3fa41bdf7e53e7a3b378` |
| `test_project_fixture_draft_http.DraftTests.test_framing_offline_auth_and_canonical_route` | PASS | 0.250 | `8867d9bc9c41613f1bcafd10f16c61d475b1cc164f4219df09d4934407c09621` |
| `test_project_fixture_draft_http.DraftTests.test_independent_binding_stop_and_c_exclusion` | PASS | 0.234 | `321f8d40d5f7d1feb33eaa5cd5fa5e0b24c560f0197fec010e4d845c9f6f4d6d` |
| `test_project_fixture_draft_http.DraftTests.test_stop_before_commit` | PASS | 0.263 | `ccc9a299e70ab9f9a496a4a5a01b62d9c697bd4adc258db029556e8c11ab2435` |
| `test_project_fixture_draft_http.DraftTests.test_get_export_stop_fence` | PASS | 0.273 | `4e4917097a12fb9f578cb1cb3741f79b98477d46d963d06e0a6b1562e0e917c2` |
| `test_project_fixture_draft_http.DraftTests.test_postcommit_uncertainty_no_retry_and_previous_contracts` | PASS | 0.298 | `242afbc56b08b0c4029a3e50d9dec99d4158d0b8407e229440d1a0a0da0b4e9f` |
| `test_stop_admission.StopAdmission.test_h02_01_saturated_ordinary_authenticated_stop` | PASS | 0.043 | `025ac45c1616014eb0f1d2d8fa753023e785ab21585734eacb989a444d3c4047` |
| `test_stop_admission.StopAdmission.test_h02_14_ordinary_route_and_ordinary_stop_parser` | PASS | 0.168 | `eccf8a193c183c38dc35d9fa3591f2cad40fe1c13141c1d46558950b37ea893c` |
| `test_project_metadata_bounds.BoundsTests.test_policy_pin_lifetime_and_no_unselected_or_conflicting_owner` | PASS | 0.017 | `612a704215e294a8e2eb5035d5bb38c4384c1f60a7730197a53f60f3b4d86658` |
| `test_project_metadata_bounds.BoundsTests.test_draft_replacement_subtract_old_and_append_clears` | PASS | 0.653 | `c94a812b98d27bb0665a52ae132d6adef263dad22dc2cf76a9fdb5cabfed11f7` |
| `test_project_metadata_bounds.BoundsTests.test_already_observed_latch_aborts_valid_edit_without_publication` | PASS | 0.028 | `3526b0898f57f70e794fea92f903de77b1ded930f9906c0b1668686f64952287` |
| `test_operator_pairing.Pairing.test_p01_public_bootstrap_no_secret` | PASS | 0.169 | `d8caa7e9ff4df09c33415da9ab84c162fa7a008e1d00b693bfbcb3d930083e56` |
| `test_operator_pairing.Pairing.test_p02_exact_manual_console_command` | PASS | 0.036 | `ef03299232040cd415a6a1a24726266c1d9610548233f933a0161b1ae3ef60d6` |
| `test_operator_pairing.Pairing.test_p03_headless_redirect_and_publish_failure` | PASS | 0.044 | `ddd5f1cb9bc6863acdf1ec93d3201dc7cf98bd3bf97ad53bf2f480532ad5e1f4` |
| `test_operator_pairing.Pairing.test_p04_invalid_and_constant_time` | PASS | 0.075 | `ae86339062061f5322839929dd7b483d1e740b4233e9a74b7f4230a486b11891` |
| `test_operator_pairing.Pairing.test_p05_expiry_exact_boundary` | PASS | 0.125 | `45eb082af77b8d9f7107b497a236482c15a67a06bf803bd98b978643b67dee42` |
| `test_operator_pairing.Pairing.test_p06_replay_and_distinct_session` | PASS | 0.077 | `4c44ecf7d68c25b11a27f30154b15dd091a334f44be0c8d8af9bd6ab3daabef6` |
| `test_operator_pairing.Pairing.test_p07_concurrent_one_winner` | PASS | 0.036 | `a3772e4af0aec4e747453cc7ace7c4c1e9fb7731a036ea3d074c13bb9e8679a6` |
| `test_operator_pairing.Pairing.test_p08_global_five_attempts_manual_reissue` | PASS | 0.068 | `c7e0729e39ff8bb402022c5fecc450a18f989ddc3f7777029889322c025c4268` |
| `test_operator_pairing.Pairing.test_p09_lost_response_no_replay` | PASS | 0.072 | `f3bdb08e3d32c97ef824eb59ccbb605a43860c10a0cc09a734d3221956009613` |
| `test_operator_pairing.Pairing.test_p10_restart_reload_no_bootstrap_fallback` | PASS | 0.083 | `737eccdf9af06c342ddcc12f86ee7cd3bd8dbd937c247f0ab4b1e510d7681a87` |
| `test_operator_pairing.Pairing.test_p11_origin_framing_schema_and_deadline` | PASS | 0.154 | `2f125751184da8852b87078ad5255f306050d4ae5dbb0b43d29c29e0b777b839` |
| `test_operator_pairing.Pairing.test_p12_rotation_old_token_and_stop_fence` | PASS | 0.066 | `6e901ce4331952b08caca9a057065e9a37591a54186ac809353e1e5864b3057c` |
| `test_operator_pairing.Pairing.test_p13_reserved_pair_never_dispatch_stop_independent` | PASS | 0.079 | `e02ae78ab458ba57caf47f465465f55fb20a7bba6f943de0dd1fb4183be146e8` |
| `test_operator_pairing.Pairing.test_p14_pair_after_stop_no_reset` | PASS | 0.078 | `0f99c06e3800b8eca44c42db77c95af1ef88e424aeb1ab06ae0ce7215b6ce6f7` |
| `test_operator_pairing.Pairing.test_p15_shutdown_blocked_reader_no_late_issue` | PASS | 0.036 | `57300d2b697672caebec961515bc321d92d791f1c24d03585aa303d0e9912ff2` |
| `test_operator_pairing.Pairing.test_p16_marker_ctrl_c_shutdown_unchanged` | PASS | 0.069 | `edf7b3714a255571e98e5d93568bc779fe327e74365acda9dd6411d24322b00b` |
| `test_operator_pairing.Pairing.test_p18_late_publish_cannot_authorize_after_shutdown` | PASS | 0.070 | `c5f31971afeb8855e1a1334e0a416bb71d425bac11409a03b49cde2ef3d149c1` |
| `test_operator_pairing.Pairing.test_p17_secret_registration_no_logging_or_persistence` | PASS | 0.145 | `f6e1f8bdebcdbee113625ca264b069ec2c9fbea32bbc6ab183400ba68a31f2bf` |
| `test_operator_import_rehearsal.RehearsalTests.capture_09_alpha_pipe` | PASS | 0.494 | `294dbc3ace0fa68e3c0974b4c0d804b101ecdb97459167dfd8dbb87a09b1bd43` |
| `test_operator_import_rehearsal.RehearsalTests.capture_10_beta_pipe` | PASS | 0.534 | `6f582024e81de96a785953d7d8b785ede47c8cbe1f70c948361e426a4f6de00b` |
| `test_operator_import_rehearsal.RehearsalTests.capture_11_partial_pipe` | PASS | 0.502 | `150029a216f94ee240a15561f3e27c437b3cad59646f65e86987078e29dbe66a` |

| Whole HTML VM script / fresh case | Pass count | Raw SHA256 |
|---|---:|---|
| `test_integrated_i5_ui.cjs` | 5 | `1534df64a3e06c9b14d5ef511a37d4bc9f2f34b7a13e960f604945e7b1ebec8a` |
| `test_adaptive_budget_preview_ui.cjs` | 7 | `d3033e03a2fdfa124413fddb235a11641bb20ee7e7c43d968f972fcdea5c35c4` |
| `test_initial_director_budget_ui.cjs` | 7 | `f02ea17cdf746caaf187ebaa5c0470a17bed71c4994859346aeb4dba8caec736` |
| `test_offline_isa_export.cjs` | 7 | `f7704097bc2d17de08cdd0f0cc0d624e8bccdfaf21ef3f771046d8d9f6810ea2` |
| `test_project_file_import_ui.cjs` | 15 | `cbd295c22f75701e59159c626530a861ba09de495a209169c503d830728675fe` |
| `test_project_create_conversation_ui.cjs` | 7 | `f97d9407ac670072f349407a68fc2d71d7b8b7809dd87fa5069492c40b6442c2` |
| `test_project_append_note_ui.cjs` | 7 | `334e62e1aa7f907df0dccb8b7101b7893048c8fabb6939fdc1274b94a7d28ee3` |
| `test_project_context_preview_ui.cjs` | 7 | `f6b4c58ea09cbf882afa5262e96f7732ce8135e75d8eb80814cedee274caf6d8` |
| `test_project_file_tree_ui.cjs` | 9 | `7cb36746b33a28337c9062946517300ab61b7581295c19b4c818a0fa09912471` |
| `test_project_fixture_draft_ui.cjs` | 7 | `e71492de11678215abe8172a96f14cbd175175c6cadd1899f4531dc51fff2e80` |
| `test_project_mission_execution_ui.cjs` | 8 | `9b0cb20994c1bf8ece75072cc2482f3bde4747ff6731825cd9343301663e41fa` |
| `test_project_goal_preflight_ui.cjs` | 8 | `25fc02847734152c84d0fe447d0fabe80948b7c6b278ad6f252af69feb741b55` |
| `test_project_mission_research_ui.cjs` | 12 | `ab73760812a5a1ac1d7737d5864125ec576619d470463901aeefb4b008a3b858` |
| `test_project_mission_pump_ui.cjs` | 15 | `bcf7a452fad94e915f1cc5ba62fd1362abc8ce7c3aa577e85bb26b65dca546ac` |
| `test_project_read_only_ui.cjs` | 20 | `a05444d5a21f529cc40e1e07724eb76593503d22ca197de3de1a9ac4c03a81c8` |
| `test_project_mission_software_ui.cjs` | 10 | `3ab43e5a90925fd66ff470d68737cb8e76eb2c23df968574c8e1983d7724ee29` |
| `test_project_pump_input_ui.cjs` | 12 | `5a7aa12d33d83209f1695d7e180d02ce7f87829dd62fcb1cca25afd6d52a02e5` |
| `test_project_registration_ui.cjs` | 7 | `16b3facbfdeca89d573baf021cb997b05e28dbc6a359b98c6e3cfbeeb0d586b4` |
| `test_project_mission_handoff_ui.cjs` | 13 | `b18486a790f04638c400c8e2037462153556f4bd061aeaec2972e4df9bb20e63` |
| `test_project_file_text_preview_ui.cjs` | 12 | `c8556cf8eadd59c57bf464660d98d3ca3121daab74349bb138613730835442bf` |
| `test_nz262_revision_ui.js` | D PASS | `23bfecbf3a590223f1000c4c97e00249ddae983b4e78258bd0bc9a313a8aadc8` |
| `test_operator_import_rehearsal_ui.cjs / capture_09_alpha_pipe` | 5 | `8041a21f6c1dbd8fd6c8301d8f6c89082b81299808d7931bf3d7d69a893b4f58` |
| `test_operator_import_rehearsal_ui.cjs / capture_10_beta_pipe` | 5 | `2c32dbbd1fb3d2eea7cc35b149c588abc0b973a993504d8ce152025e1f044df8` |
| `test_operator_import_rehearsal_ui.cjs / capture_11_partial_pipe` | 5 | `34648141c7e17c4eb144066956b3c8b895e13de1fb5ef3963e031ef449e59ee7` |

**Cutoff:** F01/F02 closed only for R1 synthetic socketless. Independent acceptance and distinct R2 authorization still required. No replay, listener/browser/native/Windows/WSL/client/credential/model/provider/START/activation/merge/main/CI/repin/payment.
