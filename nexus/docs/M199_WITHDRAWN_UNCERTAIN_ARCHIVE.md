# M-199 — Arhivare UNCERTAIN după retragerea definitivă a autorității

**Dispoziție: IMPLEMENTED (candidat), calificarea integrată completă PENDING.** Mandat: [Issue #149](https://github.com/IoanNatanael/nazera/issues/149). Bază înghețată M196 `6b6f07186f1047d837f9272cf53656a6e5c2ce00` (tree `678964f3bcbc7a638910d29a2f82ab87090c0ad5`). Branch `candidate/f12-rc3-m199-withdrawn-archive`. Nu s-au rulat inferențe, servicii, CI sau modificări în producție; fără merge în main.

## Defect și mecanism reutilizat
- O misiune cu rezultat `UNCERTAIN`, căreia Coordonatorul i-a retras definitiv autoritatea, rămânea în liste/rapoarte/semnale de atenție. Butonul Tk `Șterge` propaga `ValueError` deoarece `delete_mission` refuza orice misiune `UNCERTAIN`. Asta nu este dovada unui rezultat de succes, iar ștergerea fizică ar distruge auditabilitatea.
- NEXUS deține deja coloana `missions.archived`, înregistrarea `coordinator_disposition:<mission_id>`, tombstone-ul `mission_retired`, evenimentul `COORD_MISSION_WITHDRAWN/CLOSED` și dovada sursă `coordinator_decision:<digest>`; nu s-a creat tabel, registru, serviciu sau autoritate nouă.
- `withdrawn_uncertain_authorized` permite arhivarea exclusiv pentru `UNCERTAIN` non-chat cu dispoziție `WITHDRAWN` sau `CLOSED` înregistrată de Coordonator, rațiune/origin și SHA-256 ale răspunsului exact, plus evenimentul corespunzător. O setare izolată, coruptă sau neverificată nu autorizează arhivarea. Cuvintele de stare `CLOSED_UNCERTAIN` / `AUTHORIZATION_WITHDRAWN` din problemă descriu cazul; valorile canonice acceptate de parserul existent sunt `CLOSED` / `WITHDRAWN`.
- `archive_withdrawn_uncertain` realizează atomic doar `archived=1` și `UNCERTAIN_WITHDRAWN_ARCHIVED`, cu jurnal SQL existent. Idempotent. Păstrează `state='UNCERTAIN'`, încercările/ID-urile, textul original, răspunsul parțial, erorile, hashurile, artefactele și rapoartele. `delete_mission` pentru `UNCERTAIN` folosește această operație sigură; nu șterge date. Niciun `REPORTED`/`RESULT_READY` fals.
- `list_missions` exclude arhivele implicit pentru liste operaționale și KPI/alerte; `include_archived=True` oferă istoric complet. `get`, chat, observabilitate, diagnostic ZIP și artefactele existente rămân accesibile. Interfețele Tk și Qt au filtre explicite **Arhivate**, o comandă de arhivare confirmată doar când este eligibilă și avertizări controlate în loc de excepție necontrolată.
- Încercările retrase sunt excluse din priority review, rapoarte automate, recovery browser/engineering, re-queue, active worker polls și retry al rapoartelor amânate. Rapoartele anterioare rămân înregistrate, dar nu sunt reexpediate automat. Protecțiile existente STOP/PAUSE și integritatea probelor nu sunt eliminate. Misiuni noi, independente, rămân eligibile; un ID retras rămâne definitiv indisponibil, fără retransmitere, re-deschidere sau rerulare.

## Căi modificate
`nexus/aml/operation_actions.py`, `nexus/nexus_orchestrator.py`, `nexus/nexus_continuity_supervisor.py`, `nexus/nexus_v09_ui.py`, `nexus/nexus_ui/missions_page.py`, `nexus/nexus_chat_page.py`, `nexus/nexus_ui/backend.py`.

Teste noi: `nexus/test_m199_archive_policy.py` (10 teste portabile, politică/proveniență) și `nexus/test_m199_withdrawn_archive.py` (7 teste de integrare SQLite, arhivare/dovezi, rapoarte/restart/continuare). Fără modificări la AML, Antigravity, OpenCode, executor selection, browser rotation sau scheme SQLite.

## Dovezi testare reale
Mediu container local Python 3.13, fără checkout complet privat (DNS extern GitHub indisponibil, surse citite/publicate prin GitHub connector). S-au reconstituit proiecții ale funcțiilor relevante și fixture-uri SQLite independente, nu aplicația completă. Rezultate observate:

```text
python -B -m unittest -v test_m199_archive_policy
Ran 10 tests in 0.007s — OK

python -B -m unittest -v test_store_projection
Ran 5 tests in 0.077s — OK

python -m py_compile aml/operation_actions.py test_m199_archive_policy.py
PASS
```

**15/15 PASS în teste focalizate pe proiecții de logică**, zero eșecuri. Testele verifică proveniența dispoziției, starea `UNCERTAIN`, refuzul setărilor false, păstrarea răspunsului/încercării după arhivare, idempotența, restartul și interdicția de ștergere/ascundere a execuțiilor active. Aceste rezultate nu reprezintă un PASS al repository-ului complet sau un test UI Windows.

**NOT_RUN:** 7 teste de integrare publicate `test_m199_withdrawn_archive.py`, regresiile existente ale Coordonatorului/continuității, UI Tk/Qt pe Windows, browser real și producție. Nu se inventează numere sau rezultate.

Calificare focalizată recomandată pe un checkout exact al candidatului cu directoare SQLite și artefacte temporare, fără rețea ori inferență:

```powershell
cd nexus
python -B -m unittest -v test_m199_archive_policy test_m199_withdrawn_archive test_f12_rc3_m146_authority test_f12_rc3_continuity
```

Criterii: o misiune `UNCERTAIN` fără dispoziție verificată nu poate dispărea; una retrasă poate fi arhivată prin UI fără pierderi; `get` și istoricul explicit sunt intacte; nu există `DELETED`, noi încercări sau rezultat de succes fabricat; rapoartele retrase nu sunt reemise; un worker poate revendica **doar** un mandat nou, independent. Rularea este încă necesară înainte de integrare/instalare.

## Limite
Acțiunea este numai o arhivare administrativă vizuală și operațională, nu o confirmare că efectele istorice sunt cunoscute sau că un proces deja început a fost izolat la nivel de sistem. Coordonatorul autorizează retragerea prin fluxul său existent. Un răspuns tardiv rămâne istoric și nu poate reactiva mandatul. Producție, main, CI, merge, runtime instalat și politica Free-only/Learning OFF/Restricted neschimbate.
