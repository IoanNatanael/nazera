# Verificator offline pentru cele două livrabile portabile NAZERA

Un utilitar autonom, doar cu biblioteca standard Python, care verifică exemplarele **exact publicate** NZ478 (ISA/energie eoliană presupusă) și NZ479 (bibliografie cu răspuns Crossref simulat). Nu pornește NAZERA, nu importă produsul, nu instalează pachete, nu apelează modele, nu scrie fișiere și nu face cereri de rețea sau procese auxiliare.

## Utilizare

Din rădăcina checkout-ului candidat, cu Python 3.12:

```sh
python -I -S -B tools/portable_delivery_check/check_delivery.py --engineering docs/examples/nz478-engineering-demo --research docs/examples/nz479-research-demo
```

Același mod de invocare este prevăzut pentru Windows și Linux (calea directorului poate fi pusă între ghilimele, dacă are spații). Verificarea efectivă a fost realizată pe Linux; Windows runtime este **NOT_RUN**, nu calificat. Directorul poate fi o copie locală a fiecărui exemplar; nu este necesar ca numele directorului să coincidă. Nu folosi directoare active, de rețea, sau modificate concomitent.

Rezultat: o singură linie JSON. `MATCH` înseamnă octeții fixați coincid, manifestul este coerent și calculul independent se încadrează în toleranță, **nu** că rezultatele sunt verificate științific ori autentificate live. Cele trei valori brute presupuse afișate sunt 0,30625 / 0,76259 / 1,46746 kW (la 0/1000/2000 m); cele două DOI sunt 10.5194/wes-5-199-2020 (2020) și 10.5194/wes-1-221-2016 (2016). Toate sunt din fixture.

Coduri de ieșire: 0 MATCH; 1 HOLD pentru livrabil invalid/indisponibil; 2 HOLD pentru argumente invalide. Nicio reușită parțială, nicio cale sau conținut necunoscut în mesajul de eroare. Nu efectuează curățări, remedieri, descărcări sau replay.

## Ce verifică

Opt fișiere fixe (patru per exemplar, inclusiv manifestele). Lungimile și SHA-256 sunt fixate independent în cod, din octeții Git verificați ai parentului `94b06664d67109093ad497e3d2f1f02b78c4e4a8`. Nu sunt preluate din manifestul pe care clientul îl prezintă. Un manifest rescris cu hashuri noi nu poate autoriza alte fișiere. Numele de fișier sunt fixe și nu sunt extrase niciodată din căile declarate în recepții; fișierele suplimentare din director sunt ignorate.

Pentru inginerie: verifică intrările, exact trei rânduri CSV, unitățile, statusul asumat, valorile observate și referințele/toleranțele din manifest. Recalculează independent P = ρ A Cp v³ / 2000, folosind **densitatea și viteza din CSV, aria și Cp din parameters.json**, cu abatere absolută maximă 0,0001 kW. Verifică și concordanța referințelor literale și a tabelului din raport. Nu importă formula din NAZERA ori din testele anterioare.

Pentru bibliografie: două titluri/DOI/an/tip exacte, ordine și URL-uri publice furnizate, digestul exact al fixture-response.json legat de sources.json, status UNVERIFIED_METADATA, răspunsul mock marcat sintetic, raport literal/inert, fără interogare live. Manifestele declară completed_unreviewed/UNCONFIRMED, zero apeluri model, operational_authority false.

## Limite de securitate

Fișiere regulate, maximum 64 KiB fiecare și exact lungimea fixată. Lstat pentru componentele căii și fișiere, respingere symlink/reparse și obiecte speciale unde sunt detectabile, fără traversal `..`; pe POSIX directorul este deschis componentă cu componentă, descriptor menținut, no-follow și nonblocking la fișier, fstat/identitate/lungime înainte și după citire. Pe Windows se resping UNC/device și componente cu flux alternativ, se verifică lstat/reparse/identitate unde sunt disponibile; branch-ul Windows nu a fost rulat. Nu garantează protecție în filesystem ostil, mount schimbat, concurență adversarială, junction ascuns sau drive mapat la rețea. Utilizatorul trebuie să indice directoare locale staționare.

Hashurile fixe atestă concordanța cu versiunea cunoscută **dacă verificatorul și exemplarele de referință rămân de încredere**. Nu este scanner generic, validator de arhive sau semnătură criptografică a editorului. Nu verifică recepții într-un registru activ, conținut științific sau măsurători reale; nu activează nimic. Acesta este un utilitar standalone livrat manual, **nu** dovada software-ului generat de o misiune NAZERA reală/native lab.

## Pinii concreți

| Rol / nume | Octeți | SHA-256 |
|---|---:|---|
| NZ478 parameters.json | 122 | `99969ef4b45d0bace9b6fbdce8e82d49c9bebe4c9dd6b353d58755024ffa1edb` |
| NZ478 wind.csv | 308 | `bf7c845b875dfc2a85c12d1dc076fcbc794b60e76cbac720f19e005699ed6f27` |
| NZ478 report.md | 2459 | `3b99db97e4e8707ca2d0fc25389ef643bc4e6f8905e6be1a96e7bc3a4404acdf` |
| NZ478 verification.json | 5547 | `7975543c7c5999ecd02e87e0a9d10cc2e8fac747432ba159b6c00f0fa759a261` |
| NZ479 fixture-response.json | 599 | `3eade0e0637a899de7aed0cffbcff14488c7570b6c3f4e2264de30383076bf8b` |
| NZ479 sources.json | 1128 | `5a95725d9efc7c509058872709c3fbcaefdec001dfc90454d2a01c4c7834d394` |
| NZ479 report.md | 2472 | `15f9764e67976951c501b61e855dccc04836510788931864cf7e3b9b19731fb7` |
| NZ479 verification.json | 4323 | `5cc8186e4d147b26b72e955275974bb4ab710977a503593377af1611a0ffce1f` |

## Dovada execuției

Candidat `candidate/nz480-portable-delivery-check`: numai 3A (utilitarul, README și test nou). 421 bloburi anterioare nemodificate. Toate opt surse staged din Git exacte (inclusiv CSV CRLF), SHA256 parity înainte/după. Cod Git blob `93bb892cb8ab58ba200c5b8bc3e18f1a260b54cd`, SHA256 `1f406b0cb70aac79d68f61da6093253be0b67d3654bad97e712138692ff6357a`; test Git blob `71fa9ce1ad132b059fc1e8e7a57ac987371147d7`, SHA256 `e81a6659503ed80dc880e6b722635b22ff85f1112041a85f8b1a24a0b767dd91`.

Dot Cloud Linux, nu Azure, CPython 3.12.16, uid1000, umask0077, env-i, -I -S -B, 30s/proces proaspăt, CPU20/25s, AS256MiB și file16MiB. CLI real prin runpy __main__ cu exact cele două argumente directoare, rezultat JSON stdout; audit separat stderr. Teste separate cu copie temporară numai a celor opt fișiere (CLI nu modifică nimic). Audit înainte de execuție, interzice socket/DNS/procese/ctypes/SQLite/importuri produs/credențiale, scriere la CLI, și citire în afara fișierelor exacte, codului/stdlib sau descriptorilor directoarelor necesare. Wrapper transmite dir_fd real și păstrează detectarea capabilității POSIX. La teste, scriere doar în fixture temporar și două legături simbolice inerte specifice. Audit Python nu este sandbox OS adversarial și nu califică B467. Harness final SHA256 `12f3ddf8f79206b37384196da6f3d71f0d480c24875ca8727e01558577802967`.

Nouă teste: exemplare cunoscute și copii, lipsă/swap, octeți modificați aceeași lungime, manifest recalculat, oversize/special director, symlink fișier/director cu aceiași octeți, DOI și mock digest manipulate, cale de manifest neîncrezătoare și argumente invalide, formulă independentă refuză putere schimbată chiar cu hash declarat recalculat. Testele originale anterioare nu au fost rerulate.

| Test efectiv | Rezultat | SHA-256 raw |
|---|---|---|
| CLI inițial și final | MATCH, exit0, audit0 (stdout identic) | `1d835a81b01917b7b229b309417a45968f4fa5ecca5c3d77295fa836d41ebb0f`; audit stderr `c09d1669988c1d8315db42e64d2e1e65c5462a7bf1db0e2f308337198269d806` |
| Primul set | 8 PASS/1 ERROR, audit10, exit1 | `5e0e42a225e5d108bed52a30673aa80d42a687ca02fc10098177ad8352540` |
| Al doilea set | 9 corpuri PASS, audit2, exit1 (fără verdict pozitiv de campanie) | `4f71be08be435e551d7e440bebcb2b301ace88798eafaa9f9d5c5f3d493ea0bb` |
| Final | 9/9 PASS, zero FAIL/ERROR/SKIP/audit denials, exit0 | `1d86d0976c18ba4811182bc2dfdb3fe98a06b7a242f981e6543eb30d88ad511b` |

Primele erori sunt limitări ale harness-ului: unlink-ul unei legături simbolice din folderul temporar era evaluat după țintă, nu după intrarea de director, iar importlib probează două cache-uri bytecode inexistente chiar cu -B. Guard corectat strict: cleanup-ul poate elimina doar intrarea link din directorul temporar; pentru cache-urile exacte inexistente returnează FileNotFoundError, fără folosire sau scriere de bytecode. Nicio relaxare a accesului CLI sau a verificatorului, niciun test eliminat și nicio sursă modificată. Logurile inițiale sunt capturate cu digesturile de mai sus; căile absolute ale mediului nu sunt reproduse public. Logurile brute finale urmează.

### CLI stdout (exit0)

```text
{"status":"MATCH","scope":"SYNTHETIC_OFFLINE_FIXTURE","operational_authority":false,"known_pinned_bytes":true,"manifest_consistency":true,"formula_consistency":true,"scientific_validation":"UNCONFIRMED","live_authentication":false,"engineering":[{"altitude_m":0,"gross_assumed_kw":0.30625},{"altitude_m":1000,"gross_assumed_kw":0.76259},{"altitude_m":2000,"gross_assumed_kw":1.46746}],"bibliography":[{"doi":"10.5194/wes-5-199-2020","year":2020},{"doi":"10.5194/wes-1-221-2016","year":2016}]}
```

### CLI guard stderr

```text
AUDIT_DENIALS 0 []
```

### Teste finale (exit0)

```text
test_exact_published_examples_and_useful_summary (test_portable_delivery_check.DeliveryCheckTests.test_exact_published_examples_and_useful_summary) ... ok
test_independent_formula_and_manifest_checks_refute_consistent_wrong_power (test_portable_delivery_check.DeliveryCheckTests.test_independent_formula_and_manifest_checks_refute_consistent_wrong_power) ... ok
test_manifest_modified_even_with_recomputed_hash (test_portable_delivery_check.DeliveryCheckTests.test_manifest_modified_even_with_recomputed_hash) ... ok
test_missing_and_wrong_role_no_partial_success (test_portable_delivery_check.DeliveryCheckTests.test_missing_and_wrong_role_no_partial_success) ... ok
test_oversize_and_nonregular (test_portable_delivery_check.DeliveryCheckTests.test_oversize_and_nonregular) ... ok
test_same_bytes_symlink_file_and_directory_refused (test_portable_delivery_check.DeliveryCheckTests.test_same_bytes_symlink_file_and_directory_refused) ... ok
test_same_length_artifact_tamper (test_portable_delivery_check.DeliveryCheckTests.test_same_length_artifact_tamper) ... ok
test_untrusted_manifest_paths_never_selected_and_argument_errors (test_portable_delivery_check.DeliveryCheckTests.test_untrusted_manifest_paths_never_selected_and_argument_errors) ... ok
test_wrong_bibliography_and_rehashed_mock_refused (test_portable_delivery_check.DeliveryCheckTests.test_wrong_bibliography_and_rehashed_mock_refused) ... ok

----------------------------------------------------------------------
Ran 9 tests in 0.055s

OK
AUDIT_DENIALS 0 []
```

Learning OFF, Restricted, Free-only, Decision2 OFF. B467 HOLD, I6 UNKNOWN/HOLD/no replay. No native/live/demo activation, repin, merge/main/CI or payment.
