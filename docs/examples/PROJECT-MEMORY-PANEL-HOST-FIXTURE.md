# Memorie proiect în structura reală UI · NZ673

Integrarea este **opțională și implicit HOLD**. Pagina normală
`static/index.html` rămâne neschimbată și nu încarcă noile scripturi.
Nu este adăugat un handler HTTP și nu pornește produsul.

O gazdă cooperantă independentă, numai într-o prezentare fixture
explicită, poate încărca `static/ui.js`, apoi
`static/memory_management_fixture_ui.js` și
`static/project_memory_management_host_fixture.js` ca scripturi clasice.
Markerii inițiali sunt `data-project-memory-management-fixture="1"`
și `data-project-memory-management-session` (ID opac sintetic de 32
hex). Markerul nu reprezintă autoritate. Markeri concurenți sau modificați
închid prezentarea. Nu se transmite tokenul de pairing către callback.

Gazda apelează explicit o singură dată:

```js
installProjectMemoryManagementFixture({
  marker: "1",
  session: fixtureSession,
  observeProjection: scope => independentFixtureProjection(scope),
  confirmChange: payload => independentlyConfirmedFixtureAction(payload)
})
```

Funcțiile sunt ale gazdei fixture protejate, nu implementări implicite ale
paginii. `observeProjection` trebuie să returneze descriptorul exact
`selected_memory` din adaptorul NZ670, pentru proiectul, conversația,
generația reală UI și sesiunea sintetică cerute. Gazda trebuie să alinieze
independent selecția fixture la generația UI; adaptorul nu rescrie aceste
identități. Lipsa sau nepotrivirea unei proiecții înseamnă HOLD.
`confirmChange` trebuie să producă consimțământ independent exact și
să utilizeze adaptorul NZ670 real. Nu este suficient un callback care
pretinde salvarea.

Panoul se atașează la secțiunea `project-workspace` existentă. Citește
starea reală de selecție, istoric, inventar, generație, pairing și STOP
din `ui.js` numai pentru delimitare. Nu deduce identități, roluri sau
proveniență din mesajele `{seq,text}`. Invalidarea proiectului,
conversației, sesiunii, markerului, vizibilității sau STOP golește/ascunde
panoul și anulează confirmări vechi. O salvare incertă nu se retrimite.

Test:

```sh
node --test tests/test_project_memory_management_host_fixture.cjs tests/test_project_read_only_ui.cjs
```

Testul încarcă întregul `ui.js` real într-un DOM simulat, cu exact
patru GET-uri fixture existente și callback-uri independente simulate
pentru controlul interfeței. Nu pretinde salvări reale din acele mock-uri.
Roundtrip-ul cu SQLite real este verificat separat în testul NZ670
`test_project_factual_management_ui_fixture.py`. Nu califică browserul
real sau un server live.
