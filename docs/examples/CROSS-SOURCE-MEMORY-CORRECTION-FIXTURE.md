# Corecție între două note selectate (fixture explicit)

Acest panou opțional extinde gazda existentă `project_memory_management_host_fixture.js`, fără a schimba indexul normal sau comenzile existente CORRECT/FORGET. Nu pornește serverul, modele sau profil real.

1. Gazda fixture încarcă explicit `memory_cross_source_correction_fixture_ui.js` înaintea modulului gazdă deja existent; păstrează marker-ul inițial independent și sesiunea fixture. Parametrul opțional `crossCorrection` trebuie să aibă exact două callback-uri independente `observeProjection` și `confirmCorrection`. Configurația veche cu patru chei rămâne validă fără extensie.
2. Operatorul selectează proiectul/conversația, apoi **Compară notele selectate**. Panoul nu citește proiecția nouă automat. Două literale, surse, revizii și digest-uri SHA256 exacte sunt afișate ca text. Nu se inventează proveniență din istoricul {seq,text} și nu se afișează mesajul-sursă complet, promptul sau permisul.
3. **Propune înlocuirea integrală** și apoi **Confirmă o singură dată** sau **Anulează**. Exemplul „vreau mașină roșie cu jante aurii” → „acum o vreau albastră” nu păstrează automat jantele aurii. Nota veche devine tombstone; istoricul conversației nu este modificat. Nu este ștergere fizică.
4. Python `project_factual_cross_correction_ui_fixture.py` citește exact perechea din magazinul SQLite fixture și solicită un `CorrectionPermit` NZ716 deja aprobat, furnizat independent de gazdă. Nu fabrică permisul din payload. Verifică sesiune/generație, proiect/conversație, literal, revizie, digest și controale, apoi folosește tranzacția NZ716 și recitește exact rezultatul: tombstone fără literal vechi, noul fapt activ, fără pending rămas. STOP, drift, timeout sau rezultat neconfirmat nu declanșează reexecutare.

Limită: obiectul `SourceSnapshot` NZ716 nu conține conversația. `SelectionView` cere asociere independentă de la proprietarul fixture, serializată cu starea, DB și controlul; panoul nu o deduce. Testele folosesc o pereche sintetică independent confirmată, nu un depozit real sau o dovadă de autoritate. Pentru integrarea live este necesară o sursă verificabilă de asociere mesaj–conversație și calificarea separată a runtime-ului. START rămâne HOLD.

Rulare locală după integrarea NZ716:

```sh
umask 077
python3 -I -S -B tests/test_project_factual_cross_correction_ui_fixture.py -v
node --test tests/test_project_memory_management_host_fixture.cjs tests/test_memory_management_fixture_ui.cjs tests/test_project_read_only_ui.cjs
```

Python testează aceeași conexiune SQLite și aprobarea independentă. Testul DOM Node citește proiecția produsă efectiv de Python, trimite exact payload-ul capturat din UI către un fixture nou determinist și verifică recitirea reală, nu simulează succesul. Modificările STOP/late sunt simulări negative deliberate în VM; nu rulează browser, listener sau job real.
