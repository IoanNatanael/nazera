# Exemplu de cercetare: bibliografie offline pentru putere eoliană

**Livrabil sintetic, nu cercetare live și nu validare științifică.** Exemplul completează [NZ478 – calculul ISA și puterea eoliană presupusă](../nz478-engineering-demo/README.md), prin două referințe bibliografice relevante pentru limitele predicției puterii turbinelor.

## Fișiere

- [fixture-response.json](fixture-response.json): exact octeții **răspunsului Crossref simulat**, compus din două înregistrări publice furnizate independent; nu a fost primit de la Crossref.
- [sources.json](sources.json): artefactul original generat de producătorul existent de metadate.
- [report.md](report.md): raportul real rezultat din acțiunea de finalizare cu o singură dovadă selectată.
- [verification.json](verification.json): hashuri, dimensiuni, metadate de referință, digestul răspunsului sintetic și metadate ale recepțiilor locale sintetice.

Sources și report sunt exact octeții returnați de `ae.download` din aceeași execuție reușită. Fixture-response este exact răspunsul inert furnizat transportului simulat în acea execuție, nu un artefact primit de pe Internet. Identificatorii aleatori și căile relative `steps/…` din raport aparțin exclusiv fixture-ului. Fișierele auxiliare action.json și result.txt au fost verificate în fixture, dar nu sunt incluse în exemplarul portabil.

## Publicații și limite

Identitatea bibliografică (titlu, DOI și an) a celor două articole a fost verificată independent de coordonator pe paginile editorului la 28 decembrie 2026 și furnizată pentru acest caz. În această execuție nu s-au accesat paginile, textul integral, Crossref sau alte servicii. Lista de mai jos nu este un rezultat real al unei căutări NAZERA.

1. Lee și colaboratorii (2020), **The Power Curve Working Group's assessment of wind turbine power performance prediction methods**, DOI 10.5194/wes-5-199-2020. [Pagina editorului](https://wes.copernicus.org/articles/5/199/2020/wes-5-199-2020.html). Lucrarea compară metode de estimare a puterii care folosesc informații meteorologice; chiar și cu aceste intrări rămâne incertitudine de predicție. Pentru o etapă ulterioară, merită examinate metodele, ipotezele și erorile raportate.
2. St. Martin și colaboratorii (2016), **Wind turbine power production and annual energy production depend on atmospheric stability and turbulence**, DOI 10.5194/wes-1-221-2016. [Pagina editorului](https://wes.copernicus.org/articles/1/221/2016/). Lucrarea examinează curbe de putere măsurată, separate după stabilitatea atmosferei și turbulență. Condițiile atmosferice reale contează dincolo de densitatea standard și de o viteză presupusă.

Aceste observații sunt parafraze ale descrierilor furnizate, nu rezultate noi obținute prin citirea articolelor aici. Nu sunt copiate rezumate sau text de articol. Următorul pas de cercetare ar fi o lectură autorizată și evaluarea metodelor, datelor măsurate și incertitudinii, înainte de aplicarea concluziilor unui caz real.

**Bibliografia nu confirmă rezultatele numerice NZ478.** Calculul NZ478 este un exemplu de atmosferă standard și putere brută pentru intrări presupuse. Cele două surse indică direcții pentru aprofundare, nu demonstrează că puterea estimată se obține în exploatare și nu reprezintă o recomandare de turbină sau amplasament.

Produsul marchează catalogul în mod corect **UNVERIFIED_METADATA**, iar starea terminală este **completed_unreviewed / UNCONFIRMED**. Verificarea locală dovedește integritatea exactă a octeților și coerența proiecției bibliografice; nu dovedește că a existat un răspuns Crossref real, autenticitatea unui răspuns upstream, eligibilitatea citărilor sau corectitudinea științifică. Fără acces la text integral și fără validare experimentală.

## Dovada execuției

Parent exact `8574f572793339c35af6b01db75fe30f2176556b`, branch `candidate/nz479-research-demo-delivery`. Numai șase adăugări: acest README, cele patru fișiere ale exemplarului și testul [test_research_demo_delivery.py](../../../tests/test_research_demo_delivery.py). Nicio modificare de produs, test anterior sau exemplar NZ478.

Traseul real NZ447/NZ446 cu helper-ele originale de provenance: setup-ul existent creează un fixture izolat; misiunea sintetică inițială este închisă nefolosită înaintea misiunii dedicate bibliografiei. Aceasta utilizează un checkpoint live-shaped exclusiv sintetic pentru capabilitatea public_network necesară research și aprobarea exactă approve_crossref. Codul existent cere un plafon local pozitiv (1), dar nu s-a apelat niciun model, buget cloud 0, lab și engineering false. Nu s-a apelat start/run_loop. Nicio aprobare sau capabilitate nu a existat într-un profil real. Stubs originale de servicii, export și is_stopped sunt limitări ale fixture-ului existent, nu dovadă de securitate reală.

Un singur query public fix `wind turbine power prediction air density turbulence`, o aprobare sintetică, un apel efectiv la literature, un apel al transportului mock strict legat de exact request-ul Crossref și o citire a răspunsului sintetic. Zero acces real la rețea, registru de credențiale, model sau serviciu. Exact două înregistrări, cinci câmpuri bibliografice în fiecare, fără autor/abstract sau câmpuri suplimentare. Query/endpoint și digestul sunt păstrate de producător doar în sources.json (public și synthetic); raportul nu reproduce query/endpoint sau raw response, iar URL-urile surselor sunt afișate ca text inert.

Actualul selected finish a produs și sigilat raportul; testul verifică toate identitățile folder/fișier din recepțiile originale, dimensiuni și hashuri, apoi egalitatea octeților cu actual ae.download. Digestul declarat în sources.json coincide exact cu SHA-256 al răspunsului mock capturat. Tamper de aceeași lungime în sursa reală fixture refuzat atât la download de dovadă, cât și la download raport dependent. Verificarea portabilă ulterioară, în proces separat, citește numai numele fixe, verifică hashuri/dimensiuni, exact două titluri/DOI/an/tip/URL în ordine, randarea literală/inertă, digestul, statusul, respinge modificări în răspuns/surse/raport/hash/an/cale; nu efectuează recăutare sau replay. Flagul de captură explicit scrie numai copiile fixe ale octeților deja verificați, fără suprascriere; testele normale nu modifică exemplarul.

| Fișier efectiv | Octeți | SHA-256 |
|---|---:|---|
| fixture-response.json | 599 | `3eade0e0637a899de7aed0cffbcff14488c7570b6c3f4e2264de30383076bf8b` |
| sources.json | 1128 | `5a95725d9efc7c509058872709c3fbcaefdec001dfc90454d2a01c4c7834d394` |
| report.md | 2472 | `15f9764e67976951c501b61e855dccc04836510788931864cf7e3b9b19731fb7` |
| verification.json | 4323 | `5cc8186e4d147b26b72e955275974bb4ab710977a503593377af1611a0ffce1f` |

### Evidență tehnică și rezultate brute

Dot Cloud (nu Azure), CPython 3.12.16/SQLite 3.55.0, uid1000, umask0077, env-i, -I -S -B, 60s/proces, CPU50/55s, AS512MiB/file16MiB. Audit înainte de importul produsului: interzice socket/DNS, procese, ctypes, importuri provider/credențiale, SQLite în afara singurului studio.sqlite temporar, scrieri externe și link-uri în afara fixture-ului. Numai citirea sursei/stdlib și, în modul explicit capture, crearea exclusivă a celor patru fișiere fixe; EEXIST pentru strămoșii deja existenți ai rădăcinii fixture, fără mkdir în exterior. Nu reprezintă sandbox OS/SQL nativ. 20 fișiere originale staged verificate Git și SHA256 identice după execuție.

Pini sursă: NZ447 original test `016c722115c821c8367af09f31054873178b67f1`, NZ446 producer `c9c9547b77920ac7e6001852b409f1fac7e72311`, actual engine `9bef5f716de6abac965ff216acaeb67c1864f96b`. Test nou `fc41afdc51b08973851166eab363b3d9397a792c`, SHA256 `594ce599664c6de8c5bb5d7c9c0c2ba3c914b2e262c6ab9e5a70a308a4c19c44`. Harness SHA256 `d6d522b3e4f5851513f3825b25a22dacf5ff8664a12454eda827834d91f60b88`.

| Rulare efectivă | Rezultat | Raw SHA256 |
|---|---|---|
| Fresh capture original producer/receipt/download | 1/1 PASS, zero audit/FAIL/ERROR/SKIP, exit0 | `fe051b5711aef9a85a568269bfb43b488439ef19abcda8139cc384e4934e100b` |
| Verificare portabilă separată | 1/1 PASS, zero audit/FAIL/ERROR/SKIP, exit0 | `4f9b8774eb7cd4cf80e157fe2728e97e40fe676a2e2b5426420b8cd389427731` |

Fără eșecuri în aceste două rulări. Testele originale nu au fost rerulate ca suite complete. Logurile brute finale urmează.

### capture (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000 mode capture
test_fresh_actual_selected_research_receipt_and_delivery (test_research_demo_delivery.DeliveryTests.test_fresh_actual_selected_research_receipt_and_delivery) ... ok

----------------------------------------------------------------------
Ran 1 test in 0.170s

OK
AUDIT_DENIALS 0 []
```

### verify (exit0)

```text
Python 3.12.16 SQLite 3.55.0 uid 1000 mode verify
test_portable_sample_independent_bytes_and_negative_tamper (test_research_demo_delivery.DeliveryTests.test_portable_sample_independent_bytes_and_negative_tamper) ... ok

----------------------------------------------------------------------
Ran 1 test in 0.002s

OK
AUDIT_DENIALS 0 []
```

Learning OFF, Restricted, Free-only, Decision2 OFF. B467 HOLD, I6 UNKNOWN/HOLD/no replay. No native/live/demo activation, repin, merge/main/CI or payment.
