# NZ541 — input hidraulic tipizat, CAS HOLD

**GO_TYPED_INPUT_AND_SCOPED_READ_SYNTHETIC / HOLD_ATOMIC_DRAFT_CAS_UNAVAILABLE.**
Segmentul input-only NZ535 §2.1/§5. Nu avem o salvare nouă calificată. Nu este pregătire, claim, model, dispatch, calcul sau publicare. NZ540 HTTP B rămâne HOLD separat.

## 1. Blocaj exact (nu extindem mandatul)
Actual Store.save_draft în project_scope.py:451–459: _transaction(write=True), _cas (444–449) face composite ownership BEFORE root și verifică **numai revision**, returnează old; UPDATE are predicate project_id, id, revision, însă nici hash, nici textul vechi aprobat. Fără un parametru expected_old_digest/expected_old_text nu poate verifica preflight-ul în aceeași tranzacție. ProtectedFixtureStore._transaction (project_native_transaction_owner.py:314+) validează anchor și ledger, BEGIN IMMEDIATE etc., dar nu primește expected selected digest. Read separat din goal._read sau draft_http._selected nu poate transfera lock-ul într-un writer separat. Verificarea raw anchor înainte de apel nu acoperă cursa dintre read și BEGIN IMMEDIATE.
Mai mult: security_state.py:2005–2008 permite metadata DML pentru SCHEMA_MAP înainte de claim; _metadata_parts (1471+) acceptă forma curentă și transition PUMP (project_mission_pump_schema.py:236+, delegat mh.transition:208+) compară starea misiunii și ledger, nu schimbarea draft↔revision. Prefixul de policy/același pin nu reprezintă un CAS digest. Nu este o afirmație despre atac nativ; contractul existent nu dovedește invarianta necesară nici pentru un alt writer de metadate autorizat.
**Oracle actual, rollback-only**: pe fixture sintetic proaspăt, conexiunea existentă HostConnection component metadata admite UPDATE doar pe draftul sintetic selectat (rev0 → rev0, alt text). Apelurile reale _metadata_parts și pump.transition acceptă modificarea metadatelor în tranzacție, starea misiunii și ledger identice. ROLLBACK fără commit, anchor/DB/peer/fișiere byte-identical înainte și după. Nu este writer nou, nu se folosește ca soluție și nu califică commit invalid. Nicio încercare de save CAS din noul modul. Fereastra de atomicitate există la nivel de contract; nu substituim un UPDATE direct, un monkeypatch, o conexiune alternativă sau reanchor.

Pinii originali relevanți (identici cu baza):
- project_scope.py 7fac127e64eda503c2ed58e23083ce447a60a7d5
- project_native_transaction_owner.py e7133bc5ee141099c657d4c35e2935968208b401
- security_state.py 61efb16121db7c556ae529eedbc3dffa0125031e
- project_mission_pump_schema.py 85ffb1460e4eb222fa2a863a5e61e4e82f59de78
- project_mission_handoff_schema.py 10e50f430147a79a418ab4f35b26f4b3cf734576
- project_fixture_draft_http.py feb82ef9fae4188fa60411e89864f16d2c31c041
- project_goal_preflight.py 1aab74d6d562d21e63b8f0508f16e6a498ee4c54
- pump_execution_policy.py 01232f03c63063e5d3e670d49bc28866336a3490

## 2. Partea verificată
project_pump_input.parse_body strict bytes ASCII <=2048, exact expected_revision și parameters, canonical sorted compact JSON equality, parser refuz duplicate, bool/float/negative/-0/constant/extra/escape/whitespace, expected_revision < MAX_REVISION, cele nouă câmpuri intervalele **numai** din pump.parse_goal/canonical_goal. Typed immutable InputRequest, canonical goal și două SHA; A/B și un al treilea set independent valid; nu whitelist.
SlotApproval/Binding exact trusted independent owner, selected P ENGINEERING p/c, generation, session și expiry, același explicit ProtectedFixtureStore/lease/pin/read+draft pointer. ReadPermit independent exact rev+digest/expiry; read_slot foreign înainte de owner/root/DB, actual transaction query-only și composite _owned înainte de _scope/_view, no mission state, verificare actual digest și parse (numai empty rev0 ori canonical pump), positive protected reader exit și aceeași anchored carrier/owner/session/permit. Nu returnează draft text arbitrar, istoricul sau path; read proof nu este goal/READY/claim/run authority.
Sticky markers _project_pump_input_fixture / _project_pump_input_read_permit sunt **numai** pointeri de clasificare, nu permisele în sine. New hand.pump_input_isolated sticky inclusion în pump_isolated și denial-only _common; orphan după ștergere refuză handoff înainte de owner/root. Registry/marker identity, exclusiv P, no mixed, pin not adoptable, STOP latch și expiry.
SaveApproval tipată și owner independent pot fi observate în preflight, însă save_input nu consumă aprobarea, nu scrie și returnează HOLD_ATOMIC_DRAFT_CAS_UNAVAILABLE pentru input valid/proof exact. Nicio promisiune de one-use writer ori UNCERTAIN de commit: un writer nu a fost invocat; commit/readback fault injection pentru noul writer este NOT_RUN. Read exit loss este actual refuzat.
A și B input **distincte noi** (fiecare A0 + enable + două proiecte/conversații locale), selectat empty rev0; canonical SHA A ae9392d4bf825cbac3c6f0534c99df5850315f3984791890290f6046061dbec6, B 7fd5804854d381f142dc743430b372b3de308c12caf2596686c753515e4282b4. Actual separately approved read; peer/history/anchor/DB/fișiere identice; zero missions/grants/activity/executions/calls/tools. Aceste SHA sunt **candidate goal bytes**, nu dovadă de salvare; revision rămâne 0. Un test separat pre-seed cu Store.save_draft original califică read-back de canonical pump existent, nu noul CAS. Negative foreign/invalid/stale/nonpump/owner generation/session/expiry/STOP/mixed/lost reader/marker orphan PASS; no write, no new grant.

## 3. Următorul pas minim (mandat separat)
Autorizează explicit o modificare restrânsă a writerului existent Store.save_draft (nu o duplicare) pentru un expected old SHA tipizat, obligatoriu pentru noul lane PUMP input, comparat cu old.draft **în aceeași** tranzacție BEGIN IMMEDIATE după composite ownership/root/revision și înainte de UPDATE; verificare independentă owner/session/stop/expiry la momentul admiterii și precommit; pozitiv numai anchor/checked writer exit + independent readback. Nu modifica vechiul wire/semantica default; nicio nouă permisiune generală. Oracol same-revision drift trebuie să refuze fără DML; stale/peer/nonpump/readback loss/commit loss trebuie să fie distinși, și două CAS A/B proaspete cu revision +1 și digest exact. No retry/adoption, preserve spent and poison if actual write ambiguity. Până atunci nici HTTP/UI input write, nici prepare/run pe baza acestui modul.

## 4. Dovezi
Linux nonroot UID1000, CPython -I -S -B, env-i, umask0077, readonly source, separate fixture processes 90s bound, audit deny network/native/process/credentials/provider. Guard SHA256 ca842462524d52e7e4c72a0a04c1e40a5cda02d888b7bb95a6efd030f04114d8. Nu reprezintă calificare OS fizică. Final 12/12 oracole noi (două parsere, 10 fixture bodies) + 6/6 regresii vechi READY/draft/STOP separat; zero fail/error/skip/audit denials. Tests not listed NOT_RUN; nici NZ540 HTTP B, nici diagnostic B, nici producer/claim/dispatch noi. 215 bloburi stadializate verificate, 214 identice; unicul M este denial-only handoff. 3A.

| Grup | Exact selector(s) | PASS | SHA256 brut |
|---|---|---:|---|
| olddraft | test_project_fixture_draft_http.DraftTests.test_selected_save_reopen_empty_and_unchanged_old_projection | 1 | 81db64d8305a4e7a4cc5ca68b04a6ad3cbbb8577c662df32315d7551c6c00871 |
| olddraft2 | test_project_fixture_draft_http.DraftTests.test_wrong_pair_and_stale_before_content_or_root | 1 | 8bf27dad7dc3392036042c77b7287a06ba336931b09fb3f9929d8b654fab72cd |
| oldreadyforeign | test_project_mission_pump_claim.PumpReadyTests.test_02_foreign_and_raw | 1 | 3dd80f59bb37eb2244787923044894c202fa287979cbab8e857463f45d84df35 |
| oldreadystop | test_project_mission_pump_claim.PumpReadyTests.test_03_stop | 1 | b171621f7fc7b1759b65b23253d32f84590ac28d014602e32a55c331464eca7e |
| oldstop | test_stop_admission.StopAdmission.test_h02_14_ordinary_route_and_ordinary_stop_parser | 1 | b151155959642c06b8ee930b4aea85bf821ae4da92f3f8a169c842be36cd2b34 |
| ready | test_project_mission_pump_claim.PumpReadyTests.test_01_ready | 1 | dbaf352e35f18633b066711113d8b9454a87b7b1713703870e5f76bee1280f7d |
| za | test_project_pump_input.InputTests.test_01_empty_input_and_write_withheld | 1 | c9293bc770ebb33c91edbd2dd3e4445e50472927900dc4c06a132ccbfabfd85d |
| zb | test_project_pump_input.InputBTests.test_01_empty_input_and_write_withheld | 1 | fe0224fb06996f1fd54be6756a1c6dad1afdc4138c026c0d70fb7bf5600378b8 |
| zforeign | test_project_pump_input.InputTests.test_02_foreign_and_invalid_before_owner_io | 1 | d152f9f26493cceeae004e1affe7e34b11954c22a36f32c620def238aa135714 |
| zgap | test_project_pump_input.InputTests.test_08_atomic_gap_rollback_only | 1 | 15c2f5d8b43e83326bcb7aa8d19f794c75db8779cae0803e0a460af818eb5030 |
| zmixed | test_project_pump_input.InputTests.test_05_marker_orphan_and_mixed_sticky | 1 | 55eab57c5e7f0950fdfffec42dbfa697687ce065bd3c4aadee389506db36bd4b |
| znonpump | test_project_pump_input.InputTests.test_03_stale_foreign_nonpump_draft | 1 | 0b757a112476f1939eecc2dce162a7889a3b9b57d442bc3d81b16293063076f4 |
| zparse | test_project_pump_input.ParseTests.test_01_three_valid_not_whitelist; test_project_pump_input.ParseTests.test_02_invalid_canonical_wire | 2 | a34f54d2d52eeb38f37ff845fc240e03eeb3a32c6873dae9faf896cc65daa462 |
| zprevious | test_project_pump_input.InputTests.test_04_existing_validated_draft_read_only | 1 | 282640af1d34695bef32ca5bc1eac271ab9771b68e296f776fc3543742f73577 |
| zreadloss | test_project_pump_input.InputTests.test_07_read_exit_loss_no_writer | 1 | a8ead18f83efe08d8a7dd8fe72ddddb6b59b17e442a05dacedde43ba0dfc9842 |
| zsibling | test_project_pump_input.SiblingReadyTests.test_09_input_orphan_denies_handoff_sticky | 1 | b7b50d53bb2359696df72501ed328a0de9bb436f98a07cf17bfdf4a8fc71e678 |
| zstop | test_project_pump_input.InputTests.test_06_owner_session_expiry_and_stop | 1 | ac46d3421f47a921f386673517eec839d16153aee6cc05fdff82abc4b10bdb36 |

Qualified only read/schema/denial; CAS HOLD, NZ540 HTTP B HOLD, B467 HOLD, I6 UNKNOWN/HOLD NO_REPLAY. Learning OFF · Restricted · Free-only · Decision2 OFF.
