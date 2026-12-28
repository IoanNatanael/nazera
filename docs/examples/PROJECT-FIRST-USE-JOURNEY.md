# NZ485 — Parcurs practic: primul proiect și reluarea lucrului

**Fixture sintetic protejat, nu runtime activ.** Exemplul verifică exact componentele P acceptate, prin Handler socketless. Nu selectează un director real și nu pornește NAZERA, un browser, un model sau un proces nativ.
Bază produs: `82de97ce7caef4dfec6978d6a7bf0d5d90afda51`; tree `5e9c71ca1102aee186af1dbd4aa1fe2fff05ea41`. Learning OFF · Restricted · Free-only · Decision2 OFF.

## Ce ar vedea operatorul (parcurs verificat prin HTTP, nu interacțiune browser)

Pornim de la două proiecte fixture distincte, unul având deja o conversație „Plan atelier” cu notă și draft proprii. Root-ul de test pentru noul proiect este fixat separat de owner, dar neînregistrat. P = proiectul nou, C1/C2 = conversațiile sale; identificatorii efectivi sunt generați de Store, nu aleși de browser. Numele de proiect poate coincide cu al altui proiect, fără să coincidă root-ul sau ID-ul.

| Acțiune | Rezultat HTTP observat și verificat |
|---|---|
| Proiect nou: deschide selectorul | 200, exact un slot sintetic, fără citire root |
| Confirmă numele „Same name” | 200, proiect nou cu root VERIFIED; proiectul omonim rămâne distinct |
| Deschide proiectul | 200 detaliu exact, 200 listă conversații goală |
| Creează „Plan atelier” și „Jurnal calcul” | 201 + 201; ambele revizia 0, ID-uri distincte |
| Salvează draft în C1 | 200, revizia 1; GET draft exact, GET istoric fără draft și fără mesaje |
| Adaugă nota locală C1 | 201, revizia 2, seq 1; draft golit; istoric cu exact o notă |
| Deschide C2 | 200, draft și istoric inițial goale |
| Salvează draft separat C2 | 200, revizia 1; GET draft exact; istoric încă gol |
| Cere conversație din pereche străină, inclusiv CAS | 404 fix în ambele direcții; zero scope/draft/message/root lookups pentru pereche nevalidă |
| Încearcă salvare sau append cu revizie veche 1 în C1 | 409 + 409; zero al doilea write, bytes și ancoră neschimbate |
| Verifică slotul consumat și cere din nou aceeași înregistrare | GET 200 listă goală, POST 409; nicio reemitere sau modificare |
| Redeschide printr-un Store nou pe același fixture protejat | 200 detaliu, listă, drafturi/istoric; C1 rev 2, C2 rev 1; peer exact neschimbat |
| După retragerea bindingului registration | GET slot 403; owner-ul original păstrează claim-ul consumat |
| STOP original latched; încearcă o salvare validă în C2 | 503 HOLD_DENIED, zero apeluri Store.save_draft, zero efecte |

Textele exacte sintetice rămase în noul proiect:
- **C1, Plan atelier:** revizia 2, nota „Notă locală: am verificat ipotezele.”, draft gol.
- **C2, Jurnal calcul:** revizia 1, istoric gol, draft „Schiță separată: verifică unitățile.”
- Proiectul peer: revizia 2, nota și draftul său distincte, nicio schimbare.

## Dovadă de integritate (observații din aceeași execuție)

Store real, protected mode2, exact același pin/lease owner, verifier finit și excluderi independente, bindinguri separate pentru registration/create/draft/append/read. Pentru redeschidere se construiește **un nou obiect ProtectedFixtureStore** și bindinguri read/draft aprobate explicit de setup-ul fixture, nu se reia owner-ul registration, nu se reface slotul. Pin-ul și fișierul SQLite sintetic rămân vii; nu este restart de proces, reboot, profil real sau re-pair nativ.

La fiecare checkpoint: rânduri SQL exacte comparate cu inventarul/reviziile așteptate, SnapshotPair protejat, raw anchor decodat identic și readback validat, independent oracle NZ411 recalculează metadata SHA256. Readbacks verifică rândurile și SnapshotPair; cazurile negative, redeschiderea și STOP verifică suplimentar egalitatea integrală a snapshotului, inclusiv bytes SQLite și ancoră. 15 checkpoint-uri cu parity pozitiv; 43 cereri HTTP verificate în această singură execuție: 27×200, 3×201, 8×404, 3×409, 1×403 și 1×503.

- Ledger SHA256 neschimbat: `cd9ea47e3bbf5dc46e622836d262c1d5c7adb4b5a5dce752f98f636b7cc7e708`.
- Metadata inițială (2 proiecte, 1 conversație, 1 notă): `fffe14769ca8536d7502110a611c73cee7f4373f4775420d056576fd340e559e`.
- După registration: `ebdd7159a5cd20b5a3ae7c95f66470c234111ab422114cb46179811f003db354`.
- După C1: `6b585129d832c3c0347ae944c38167b2a35c10213c962786be0375dd2d754aa2`.
- După C2: `e18ab54ad7415043b0f1adc12fcdd46c26cb52afbeb0eaa198ca384f7317ae35`.
- După draft C1: `1781df924d552249f18277405e77e7da1f6dd777a870f0c8b41ca4fd7e780a8b`.
- După nota C1: `c74f6a5e4866cf25f974a9dc46785ec42019e0fda31d56a6193e66899712cc49`.
- După draft C2 și până după STOP (3 proiecte, 3 conversații, 2 note inclusiv peer): `73d4182e3d39bff65d5fdde269914c6dcee51365a43dda537ba56ea266cd38d4`.

Aceste digesturi provin din fixture-ul efectiv și nu sunt constante de așteptat la o execuție nouă cu ID-uri generate. Așteptarea verificată este tranziția exactă și parity, nu reproducerea UUID-urilor.

## Execuție și limite

Test unic `tests/test_project_first_use_journey.py`, metodă `FirstUseJourney.test_first_use_and_resume`; verificare actuală Dot Cloud Linux UID1000, CPython 3.12.16 / SQLite 3.55.0, env-i, UMask0077, -I -S -B, timeout 55s. 32 fișiere-sursă din parent staged cu Git blob exact; niciun produs/oracol original modificat. Reutilizează actual NZ482 setup, actual BoundedFixture și H02 fake socket / unrelated stubs. Spies call-through pentru non-acces și writer STOP, fără substituirea rezultatelor de produs. Audit înainte de importurile produsului (stdlib ctypes/wintypes/sqlite3/fcntl preloaded), reads stage/stdlib/disposable, writes și SQLite exclusiv disposable; socket/network, subprocess, dynamic native și importuri de provider/credential/model refuzate. Audit Python nu reprezintă containment kernel sau OS identity.

Actual: 1/1 PASS, RC0, 0 FAIL/ERROR/SKIP, 0 audit denials. Prima execuție coerentă, fără retry. Raw SHA256 `834b369ac597e83e5e4992a7984c6f99c6acf43a1b5dadf2239f4ee91d7d7820`. Rezumat raw:
```
JOURNEY VERIFIED C1 revision=2 messages=1 draft=empty; C2 revision=1 messages=0 draft=exact; peer unchanged; STOP latched; no restart
ok
Ran 1 test in 0.258s
OK
AUDIT_DENIALS 0
```
Nu califică browser real, first-use Windows/root real, restart, durabilitate fizică, integrare/launcher, B467, I6 sau activare. Nicio cerere reală de provider/credential/model, plată sau main/CI/merge. Tranzacțiile au efect exclusiv în fixture-ul temporar, curățat după test.
