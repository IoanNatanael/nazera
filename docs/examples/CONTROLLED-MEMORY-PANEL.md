# Panou memorie proiect · fixture NZ670

Componentă de interfață separată, neîncărcată în produsul obișnuit.
Nu deschide un server și nu schimbă START/HOLD. Refolosește memoria
fixture reală NZ658 (append protejat, pin și SQLite) și acțiunile fixe
de corecție și uitare logică. Nu acceptă editări arbitrare.

- Inspectează literalul selectat și revizia, sau starea de memorie
  activă goală după uitare.
- Propunerea nu scrie nimic. Confirmarea separată transmite acțiunea
  exactă și necesită consimțământ independent al proprietarului fixture.
- Corecția demonstrativă este roșie/aurii → albastră/argintii numai în
  Atlas. Lumen rămâne read-only în această probă.
- Uitarea logică păstrează tombstone-ul fără literal și lasă mesajul
  din istoric intact. Nu este ștergere fizică.
- Schimbarea proiectului, conversației, sesiunii, generației, vizibilității,
  STOP sau stării sursei invalidează propunerea; la rezultat ambiguu nu
  se repetă operația.

**Contract fixture**: host-ul injectează rezultatul
`selected_memory(binding, observe).selection` în observer-ul sincron
al `memoryManagementFixtureUI.create({observe,confirmChange})` sau
`mount(root,{observe,confirmChange})`. Host-ul observă actual independent
selecția/STOP înainte și după mutații, actualizează observer-ul și apelează
`refresh` la fiecare schimbare de context. Nu se transmit receipt-uri,
conexiuni DB sau permise prin JSON. La click-ul de confirmare host-ul emite
un `Intent` independent pentru payload-ul exact și invocă
`confirm_change(binding,payload,intent,observe)`. Statusul este numai
SAVED_VERIFIED, HOLD sau UNCERTAIN. Host-ul nu înlocuiește consimțământul
explicit cu textul din UI. Un răspuns afirmativ nu afișează literalul vechi
drept curent; se așteaptă observația independentă a noii revizii.

Testele folosesc componenta DOM simulată și un roundtrip real
JavaScript → stdin/stdout local → adaptor Python → SQLite → JavaScript:

```sh
node --test tests/test_memory_management_fixture_ui.cjs
python -B -m unittest discover -s tests -p test_project_factual_management_ui_fixture.py -v
```

Acest lucru nu califică browserul Windows, autoritatea nativă, managerul
live sau persistența profilului real. Pentru proba interactivă de terminal
deja disponibilă: `python -I -S -B tools/operator_rehearsal/controlled_memory_preview.py --preview`.
