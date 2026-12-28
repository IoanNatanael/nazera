# NZ486 — Preflight local al obiectivului salvat

Candidate detached fixture only. Parent `7c4fd6cb98db8ca16e0a6bec3c9147b8f814e1d6`. Learning OFF · Restricted · Free-only · Decision2 OFF.
**DATA_ONLY / operational_authority=false / actual_budget=UNKNOWN / semantic_assessment=NOT_PERFORMED.** Nu este plan executabil, decizie Director, prompt, estimare de buget sau creare de misiune.

## Reutilizarea exactă, fără al doilea Director
- `project_scope.py` (`7fac127e64eda503c2ed58e23083ce447a60a7d5`): _id, _revision, _text; draft strict UTF-8 <=16384 bytes, fără NUL, CAS existent. Preflight cere nonblank și cel mult 5000 caractere din textul literal (mai conservator decât limita trim din create), fără normalizare a draftului. SHA256 intern al bytes-ilor UTF-8 exacți.
- `project_fixture_draft_http.py` (`feb82ef9fae4188fa60411e89864f16d2c31c041`): _store verifică read/draft binding exact, ProtectedFixtureStore mode2 și lease/pin/shared STOP. _selected efectuează _owned(p,c) **înainte** de _scope și _view într-o tranzacție reală protejată read-only; nu citește istoricul pentru răspuns. Anchor validation intern rămâne cea existentă.
- `autonomous_engine.py` (`9bef5f716de6abac965ff216acaeb67c1864f96b`): create MAX_GOAL=5000, resolve routes, workspace(mid), write mission.md, INSERT agent_missions și event; este global, nu este permis în P. decision_prompt compune obiectivul și starea, validate admite o singură acțiune și verifică dovezi/rute/permisiuni. **Nu importăm sau apelăm** aceste funcții.
- `autonomous_tools.py` (`2f930cf18a5123d451e902f755c83af249502b3e`) CAPABILITIES actuale: calculate, isa, research, data, inspect, simulate, lab, delegate, review, finish, stop. Folosim numai conceptele relevante în checklist, nu importul modulului (care ar introduce runtime/provider dependencies); niciun arg/action/route și nicio calificare de disponibilitate. Lab și simulate rămân separat condiționate; research metadata nu este full text; review/finish necesită dovezi.

## Contract detached
GoalSelection strict (p,c,revision,digest,category explicit SOFTWARE/ENGINEERING/RESEARCH). GoalFixtureOwner extern, independent, emite GoalApproval imutabil și observe_goal proaspăt distinct; exact server fixture existent cu read/draft, lease/pin identity, verifier/exclusions, shared STOP, generație și P. _bind_fixture explicit, owner păstrează identitatea bindingului, fără default sau emitere automată. Port cooperant sintetic; nu certifică principal OS sau root nativ. Niciun browser/HTTP/UI entry point, nicio persistență sau grant suplimentar.
- preview(binding, selection, mode="P") verifică independent owner/approval și scope înainte de read. Default/unknown/C/D, orphan C attr, offline, nonrestricted, read/draft/lease mismatch sau STOP => HOLD. Nu rederive category din obiectiv.
- Actual _selected; exact p/c/revision și digest al textului salvat. Blank, stale, oversized, foreign, invalid => generic GoalHold(status HOLD, authority false, budget UNKNOWN). Fără eroare brută sau date; foreign _owned înaintea root/content.
- Construiește un GoalPreview frozen cu tuple fixed checklist/deliverable/evidence/missing prerequisite types și capability concepts. Prerequisite types sunt **UNCONFIRMED_TYPES_ONLY**, nu dovezi că lipsesc efectiv sau o evaluare a conținutului.
- Recheck owner/approval/lease/pin/STOP, actual al doilea _selected read cu același p/c/revision/digest și literal exact; recheck independent după positive reader exit înainte de release. Dacă drift/STOP/eroare după orice read, HOLD, fără replay. Point-in-time, nu atomică admitere viitoare.
- Preview <=4096 bytes; nu eliberează textul obiectivului, digest, IDs, nume conversație/proiect, root, path, account, model, route, raw snapshot sau tokeni. Fără interpretare semantică, execuție de instrucțiuni sau text de la model. Obiectivul literal rămâne doar în draftul local existent. O viitoare trimitere brief/mission cere autorizare separată.

## Exemple sintetice din testul real
| Categorie aleasă explicit | Obiectiv reprezentativ (rezumat fixture) | Checklist și livrabil sugerat, nu executat | Dovezi / prerechizite neconfirmate |
|---|---|---|---|
| SOFTWARE | verificator CSV offline | criterii/negative înainte de implementare; implementare mică și teste; comparare independentă, usage și limite | oracole, rezultate teste, integritate, review; source scope, criterii, lab calificat, approval, budget |
| ENGINEERING | densitate ISA la două altitudini presupuse | unități, ipoteze, referință și toleranță; calcul/șablon autorizat dacă aplicabil; tabel/grafic, deviații și raport | referință analitică, parametri, deltas/toleranțe, integritate; unități, referință, calificare template, approval, budget |
| RESEARCH | bibliografie privind densitatea și puterea eoliană | întrebare/criterii; metadata vs full text, DOI/publisher/proveniență; comparație contradicții și raport cu citări | identitate, status metadata/text, contradicții/limite, citation trace; criterii, public query aprobat dacă necesar, acces text dacă necesar, approval, budget |

Actual la revizia 4 a fiecărui fixture: SOFTWARE 1033 bytes, ENGINEERING 1145, RESEARCH 1100, exact două readbacks per rezultat și parity DB/anchor. Nicio estimare de calls/tokeni. Un alt draft ostil, ales în aceeași categorie, produce preview identic fără a interpreta textul.

## Actual verification
Dot Cloud Linux UID1000, CPython 3.12.16 / SQLite 3.55.0, env-i, UMask0077, -I -S -B, timeout 55s. Real BoundedFixture prin original NZ470 setup, actual saved CAS HTTP înainte de approval, independent owner observe real fixture locks/identities. Preflight itself detached and read-only; H02 unrelated services and export boundary stubbed only by existing harness. Audit before product/test import (stock ctypes/wintypes/sqlite3/fcntl preloaded), exact source and fixture IO, deny socket/network/process/native dynamic and credential/model imports. Python audit not kernel/physical isolation.
- 7 tests, initial **7/7 PASS RC0**, raw SHA256 `78fdf3d7e9e766f625c36d4d4816d7fb35f273b98ea01d240ef3a91fa68d0dc3`.
- Supplemental final current approval recheck plus actual late owner/STOP after second read, **7/7 PASS RC0**, 0 FAIL/ERROR/SKIP, 0 audit denials. Raw SHA256 `3888e2df9700bb8f5f45c751dbc450742a3735a495c0459d562efd4b0bc9ab8c`.
- Oracles: three representative positive categories; wrong request/binding/default/mode/orphan C/offline/nonrestricted/foreign before root/draft/history; stale revision/digest, blank, 5001 chars, exact 16384 byte draft and unchanged endpoint rejection >16384; hostile literal same fixed checklist; readback loss, actual controlled independent saved revision change between two reads (only the test's explicitly injected external writer), owner generation drift after second read, real shared STOP after second read and pre-read. Positive spies: exactly two selected reads, zero writer, history, global create, export/registry; no actual autonomous_tools/model/credential imports; snapshots DB+ledger+metadata+anchor identical apart from the separately injected test writer.
```
SOFTWARE revision 4 selected_reads 2 preview_bytes 1033 DATA_ONLY budget UNKNOWN anchor/DB parity True
ENGINEERING revision 4 selected_reads 2 preview_bytes 1145 DATA_ONLY budget UNKNOWN anchor/DB parity True
RESEARCH revision 4 selected_reads 2 preview_bytes 1100 DATA_ONLY budget UNKNOWN anchor/DB parity True
Ran 7 tests in 0.902s
OK
AUDIT_DENIALS 0
```
36 staged original source blobs verified; no product/original test edits, no persistence, new HTTP/UI, authority change, live/native, provider/model, actual budget/quota, activation, B467, I6 replay, main/CI/merge/payment. Browser, native, global mission integration remain HOLD.
