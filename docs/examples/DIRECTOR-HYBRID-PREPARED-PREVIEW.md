# Director LOCAL V3: sumarul memoriei hibride pregătite

Panou opțional pentru **PreparedHybridContextRequest** NZ721; nu înlocuiește previzualizarea V2 și nu este încărcat din indexul normal. Nu pornește serverul, modele, transport, răspuns, rezervări sau START.

1. Proprietarul independent păstrează obiectul exact deja pregătit și acordul original. `HybridViewApproval` separat, confirmat o singură dată, permite inspectarea locală strict pentru metadate. `HybridScope` observat independent leagă proiectul, conversația, revizia, generația, sesiunea fixture, turn-ul și hash-urile cererii/promptului/sursei. Obiectele sau aprobările vechi nu pot fi reutilizate automat.
2. `preview` verifică din nou bytes/hash-uri exacte, starea READY protejată V1, memoria factuală/semantică selectată și dovezile curente. Proiecția către UI conține numai numere/stări și un digest de corelare `binding_sha256`; nu conține IDs, atributele notelor, prompt, query, surse sau alias-uri de dovezi. Digestul nu este afișat.
3. Gazda fixture încarcă explicit `static/director_hybrid_prepared_preview_fixture_ui.js` și montează componenta cu `observe` și `readPreview`. Observația trebuie să fie exact `{fixture:'DIRECTOR_HYBRID_PREPARED_PREVIEW_V1', binding_sha256, enabled:true, stop:false, visible:true}`, digestul derivat independent din selecția aprobată. Click **Verifică sumarul pregătit** consumă o singură citire; STOP, schimbare selecție/sesiune/turn, date malformate sau rezultat întârziat refuză afișarea. Fără callback independent nu există autoritate.

Exemplul real **sintetic** din test: 5 fapte acceptate selectate, 1 propunere neconfirmată, 2 doar semantic, 2 analogii fără cuvinte comune, 1 ⭐ explicită; REUSE_FACT din 2 dovezi independente fixture. Aceste analogii sunt potriviri sintetice, nu adevăruri validate extern. Variantele cu dovadă lipsă/expirată afișează REVERIFY_SPECIFIC, zero dovezi; fără inferență facturare. Intrare 4570 bytes în exemplu, rezervă factuală 3072 bytes și rezervă dovezi 1536 bytes (limite aprobate de compunere, nu rezervări de execuție). Tokenii reali rămân necunoscuți. READY V1 este doar referință; V3 NOT_RESERVED / NEAUTORIZAT. START rămâne HOLD.

Rulare locală după integrarea NZ715/NZ721:

```sh
umask 077
python3 -B -m unittest discover -s tests -p test_project_director_hybrid_prepared_preview_fixture.py -v
node --test tests/test_director_prepared_preview_fixture_ui.cjs
```

Testul Python pregătește cererea efectivă prin NZ721 și trimite către DOM-ul Node numai sumarul rezultat și digestul; nu generează o cerere falsă sau un răspuns AI. Proprietarii cooperanți serializează starea și accesul la fixture, nu demonstrează tranzacție între magazine, runtime live sau model real.
