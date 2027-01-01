# Director LOCAL · sumar cerere pregătită (NZ686)

Panou fixture independent, neîncărcat în indexul obișnuit. Nu înlocuiește
sumarul de context NZ477: acesta arată metadata unui context de proiect,
iar NZ686 arată bugetul și dimensiunea cererii **V2 reale pregătite prin
NZ679**, fără divulgarea promptului.

Gazda cooperantă independentă păstrează exact obiectul
`PreparedContextRequest` returnat de NZ679; nu îl reconstruiește din
istoric, JSON ori hash. Pentru afișarea explicită, emite o nouă
`ViewApproval`, cu selecția exactă, scope proiect/conversație/revizie,
generație și sesiune sintetică, observate independent. Adaptorul
`project_director_prepared_preview_fixture.preview` consumă numai
consimțământul pentru o citire; nu consumă o autorizație de execuție,
nu repetă pregătirea și nu deschide un transport.

Verifică obiectul exact, hashurile interne și limitele aprobate,
READY original cu utilizare zero, snapshoturile de dovezi și memorie
actuale, respectiv STOP și identitatea selecției. Ieșirea JSON conține
numai metadata bounded, fără prompt, corp de request, evidențe sau
chei. `PREPARED_NOT_SENT` nu este o autorizare de runtime.

UI opțional: `directorPreparedPreviewFixtureUI.mount(root,{observe,readPreview})`.
Observer-ul sincron al gazdei trebuie să furnizeze scope-ul exact
`project,conversation,revision,generation,session,enabled,stop,visible`.
Callback-ul `readPreview` trebuie să invoce adaptorul protejat doar
după aprobarea independentă. Gazda apelează `refresh` la schimbare de
scope, sesiune/generație, STOP sau vizibilitate. O citire este explicită,
fără polling/auto-retry; răspunsul întârziat după schimbare este ignorat.

Panoul arată:

- Director, LOCAL, model inert (nerulat).
- Octeți UTF-8 de intrare și overhead conservator versus cap.
- Limită de ieșire 3000, fereastră 8192; tokenii reali UNKNOWN.
- Bugetul fixture READY: 4 pași, 1 apel local, 0 cloud, 1 tool,
  600 s; utilizare zero.
- Admitere runtime NEAUTORIZATĂ; fără transport, răspuns sau cost dedus.

Teste (fixture POSIX privat; umask 077 obligatoriu):

```sh
umask 077
python -B -m unittest discover -s tests -p test_project_director_prepared_preview_fixture.py -v
node --test tests/test_director_prepared_preview_fixture_ui.cjs
```

Testul Python construiește efectiv cele două fixture-uri protejate NZ679,
obține request-ul pregătit și trimite doar proiecția metadata către
Node local. DOM-ul este simulat, nu browser calificat. Directorul real,
modelul, admiterea și execuția runtime rămân necalificate.
