# NZ442 | Demo de proiecte - fixture offline, fără lansare

**Candidat de verificare, NU activare.** Părinte fix `6a0dc262a6f3299d31d5e5640fd74e5aa0a62c97` (NZ438 UI + [review static](NZ438-PROJECT-UI-STATIC-REVIEW.md), blob `13077acea590aa9f883506b85029058000a3fe38`). NZ433 `ea859f76f0ffa2b8f9e337b8bc5fe1c92c72d43e` read-only acceptat; NZ411 bounded metadata și [NZ420](NZ420-NATIVE-BOUNDED-ENVELOPE.md) cinci forme documentate, nu reproduce aici campania Windows.

## Checker executabil (numai POSIX, checkout fix, proces nou)

Din rădăcina checkout-ului candidat, în mediul offline autorizat:

```sh
NAZERA_SESSION_POLICY=restricted python3 -I -S -B tools/project_fixture_demo.py
```

Fără argumente, fără configurare, fără instalare. Nu pornește serverul, browserul, consola, API-ul real sau runtime-ul. Refuză non-POSIX, procesul deja asociat aplicației/profilului, alte lock-uri fixture, modul non-Restricted sau argumente. Creează un singur `studio.sqlite` privat, temporar, cu owner-ul sintetic existent NZ411 și schema veche exactă. Verifică vechea ancoră prin referința independentă, consumă o singură aprobare de enable, verifică mode2 și politica PROJECT_METADATA_BOUNDS_V1. Nicio migrare live, nicio selecție de folder real. Root proof este explicit sintetic (etichete fixe), lock-urile și tranzacțiile POSIX ale DB-ului sunt reale, nu dovadă de izolare fizică sau antirollback.

### Ce va verifica

| Proiect | Conversație | Istoric fix |
|---|---|---|
| Proiect Atlas · Demo | Jurnal de lucru | Atlas: am verificat lista sintetică. / Atlas: următorul pas este revizuirea offline. |
| Proiect Lumen · Demo | Jurnal de lucru | Lumen: am notat ideile pentru exemplu. / Lumen: istoricul rămâne separat. |
| Proiect Atlas · Demo | Conversație goală | 0 mesaje |

ID-urile sunt generate intern de Store; nu sunt valori fixate artificial. Exact 2 proiecte, 3 conversații, 4 mesaje, 155 bytes UTF-8 în mesaje (draft-uri goale). Digestul metadata depinde de ID-urile noi; checkerul verifică independent framingul canonic și toate rândurile. Limite 4.194.304 bytes text/4.812.154 bytes stream, proiecte 32, chats 16 și mesaje 4096, fără rerularea formelor de stress NZ420.

- Refolosește `BoundedFixture`, `Roots`, `reference_v1`, `oracle`, `ProtectedFixtureStore`, `_bind_fixture`, `Handler.handle_one_request` și `FakeSocket` din sursele fixate. Serverul este numai obiectul LocalServer fără constructor, socket sau bind; cererile HTTP sunt bytes în memorie, nu trafic. GET-uri exacte NZ433, token sintetic intern în memorie; înainte de binding 403 HOLD_DENIED, token greșit 403, cross-project/necunoscut 404 NOT_FOUND fără acces la content, root lipsă 409 HOLD_MISSING. Nicio alternativă globală.
- Verifică JSON exact, headers și readback ancorat, rândurile și bytes DB neschimbate în faza read-only. Export guard este **spy cu allowlist închis de răspunsuri exclusiv sintetice**, în același spirit ca harness-ul NZ433; boundary-ul real de credentiale/export este NOT_RUN. Nu se citesc credentiale, nu se injectează token sau binding în aplicația normală.
- STOP explicit sintetic trece prin parserul Handler existent, confirmare inițială 202 PERSISTENCE_UNCONFIRMED și latch; apoi o singură invocare a workerului existent de reconciliere pe același DB protejat (nu watchdog). Marker și ledger persistate, metadata neschimbată, status PERSISTENCE_RECORDED, cleanup UNCONFIRMED. GET scoped rămâne permis; o încercare de editare directă doar în fixture este refuzată cu rollback, fără POST de metadata, fără retry.
- La succes, revocă obiectul binding/token, închide lock-urile și șterge directorul privat, retrage pin-ul după ștergere. Raportează `FIXTURE_DEMO_OFFLINE_PASS` numai după cleanup verificat. La eroare: HOLD, fără reanchor, redeschidere sau fallback. Testele acoperă și pierderea owner-ului, drift ancoră, readback ambiguu și STOP marker eșuat. Nicio dovadă de termination fizică.

## Checklist pentru demonstrația viitoare (operator, mandat separat; NOT_RUN)

1. Review și aprobare explicită a candidatului exact; confirmă metodă separată de launcher/owner protejat pentru un fixture nou. **Acest checker NU produce un server reutilizabil**; după execuție șterge DB-ul. Nu porni produsul din acest branch și nu transfera DB-ul într-un profil normal. Backend-ul obișnuit rămâne OFF.
2. Doar după aprobare separată a unei legături fixture-native/launcher existente și validarea mediului, operatorul pornește demonstrația controlată și folosește pairing-ul normal din consola interactivă, cod nou temporar. Nu folosi tokenul sintetic din checker ca token real.
3. Proiecte → Atlas → Jurnal de lucru: vezi cele două mesaje Atlas. Lumen → Jurnal de lucru: vezi numai mesajele Lumen, același nume dar alt ID. Atlas → Conversație goală: ecran empty.
4. Schimbă rapid Atlas/Lumen și conversațiile; istoricul vechi dispare, răspunsurile întârziate nu se afișează. Reîncarcă manual; fără composer, fișiere sau execuții. Legacy rămâne explicit separat.
5. Oprire de urgență: în fixture, observă STOP și diferența dintre persistat și terminare neconfirmată; fără pornire/redo. Oprește demonstrația, confirmă invalidarea pairing-ului, proprietatea și eliminarea exclusiv a fixture-ului. Orice drift/cleanup incert → HOLD.
6. Windows/nativ, browser real, fizic, UI/CSS efectiv, egress, live roots/profil, model, ingestie, runtime, deploy: toate NOT_RUN/HOLD aici. Nu se oferă bypass, launcher alternativ sau instrucțiuni de activare.

## Teste și artefact

`tests/test_project_fixture_demo.py` (selector numai fixture), separat `test_project_read_only_http` și `tests/test_project_read_only_ui.cjs`. Campaniile din cloud folosesc importuri/lecturi exact staged, guard offline, fixture temporar și Node permission/VM fără network; rezultatele finale, digestul manifestului și transcriptul sunt în commit-ul de livrare. Nicio modificare a testelor sau codului acceptat. Fără CI, merge, producer/model, credentiale, instalare sau real PC. Learning OFF · Restricted · Free-only.
