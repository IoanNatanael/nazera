# NZ546 — Input PUMP confirmat → READY, același pin

**GO_SYNTHETIC_PUMP_INPUT_READY / HOLD_NO_CLAIM_NO_DISPATCH.** Bază `438de6fa58550d57741dcf620c8aa2a886f4dcc9`. Implementare a NZ545 §§2–5, strict private in-process, fără endpoint/UI, fără operațional authority. Learning OFF · Restricted · Free-only · Decision2 OFF.

## Contract implementat
- Exact InputReadyPermit/owner, original HTTP Binding/_Phase, request/saved identity, new reader permit, save body/goal hashes, pair/raw anchor, exact GoalBinding, PumpApproval proprie cu MID nou, root/exclusion/lease/pin/session/generation/expiry. Foreign pair/type before owner/content. Actual bridge._read NEW plus fresh scoped selected root/draft read and positive reader exit matching saved pair. No adoption of PENDING/HOLD. No marker/attempt reset or rebinding.
- Registry retired per original pin, unchanged original input/HTTP pointers and spent proof. Nonblocking phase lock, direct reader tickets until exit, mode2 PUMP metadata BEGIN tickets including probe + older open connections, release on positive rollback/commit/close. Cutover refuses active readers/writers; after retirement raw metadata BEGIN/DML/commit refused, no additional SQL permission or table. Classification sticky even after marker loss. Separate registry/phase locks; classifiers moved outside binding registry critical sections to avoid inverse registry locks. No registry lock across owner/DB/content calls.
- RETIRED_PREPARING before consume/binding; exact context/thread/only active candidate and atomic publish of existing handoff binding pointers. One entry before callbacks; exact stage ticket for actual host.connect (validation probe and subsequent BEGIN), exact connection identity/expected pair/raw. Existing _pump_writer_check uses actual before/after pair at pre-anchor, after anchor, after commit/positive checked read. Actual original prepare_ready once: one consume, one claim, one exclusive mission.md/fsync, original atomic checkpoint/created/association, same pin; additional final exact scoped read + file after core. No duplicate writer, added DML, authority upgrade, external call or producer. Stage completion READY_ONLY, retired HOLD/UNCERTAIN, no backward transition. No standalone goal preview or selected claim/run/historical authorization from this lane. Existing STOP latch remains unchanged.
- Loss after consume/claim/file/pub/reader exit retains spent and pin poison; no anchor restoration/replay. Exact owner/currentness and stage check; deny routine double entry without consuming. Restart proof is non-adoption/refusal with existing anchor and unavailable registration, not a physical restart test. Threat model cooperative fixture, not hostile Python removing authorizer or native antirollback.

## Actual independent same-pin journeys
Fresh separate synthetic A (25mm) and B (32mm). Actual socketless GET200/POST200/GET200, exact one same Store.save_draft CAS rev0→1, one separate transition consent, same original pin/lease/DB inode/p/c/revision paired with fresh unique MID. Existing checked claim and exclusive canonical mission.md, actual created event seq1/checkpoint/association, independent PumpReadyTests.snap recomputes metadata and ledger, project/peer/history/draft rows parity. Result READY/HOLD_NOT_STARTED/false, zero Used; zero grants/exec/activity/execution_claim, no steps directory and no producer. Subsequent old GET/POST 403, renderer None and direct read/prepare deny. Third pure lexical schema validated, not whitelist.

| Fixture | Draft SHA256 | Actual final metadata SHA256 |
|---|---|---|
| A | ae9392d4bf825cbac3c6f0534c99df5850315f3984791890290f6046061dbec6 | 7cf3cf54a5ddbb0b1c5259d54f24415b8ce605d545b8418597fea85b83e5c94d |
| B | 7fd5804854d381f142dc743430b372b3de308c12caf2596686c753515e4282b4 | b649ac7ee65d35ffc5c5bba1fcc7f3ec012b61074cc8840136182ef392f1d5e1 |

Both ledger SHA256 `21cdccb8fd36a5aa3e2b70aedf5d4dbbbe7f9d93276fc8db87c8ee870549719a`. No physical measurements or numeric producer execution in new transition. Prior targeted F01 is historical A regression on fresh independent fixture, not historical HTTP B.

Actual final **45/45** (19 new, 26 unchanged regression selectors), each separate fresh nonroot synthetic process, 0 FAIL/ERROR/SKIP/audit denials. UID1000, CPython3.12.16/SQLite3.55.0, env-i, UMask0077, -I -S -B, source readonly, deadline90s per process, audit refusal network/process/provider/credential/native imports/effects; stdlib bootstrap only. Guard SHA256 `841a0fec8701952da3b071730e733525eb2423935c753763413e5adcbf4b194c`. Guard is cooperating Python audit, not native isolation qualification. Development freshwater tests before final registry-lock ordering hardening also passed; final exact campaign below, no former interrupted fixture replay. 231 original staged Git blobs exact before; 225 unchanged on disk after; 6 intentional modified, 2 new source/test. Tree verification separate.

## Final raw log SHA256, exact selectors
| Selector | SHA256 |
|---|---|
| test_project_pump_input_ready.InputReadyTests.test_01_same_pin_actual_ready | 4cb288a9707ac67612f402ddc51b8ec02ed89d4b6bf73a948d6a09b5c69ec98b |
| test_project_pump_input_ready.InputReadyBTests.test_01_same_pin_actual_ready | 25d0c17a7e9df41cecebedbfdbef640c2471218846894a066afc84e2576166b5 |
| test_project_pump_input_ready.InputReadyTests.test_02_foreign_and_unapproved_before_io | 27f0af7e1d5029dd8836280b31ff02bdef8f1d01980ff566a4d99fe2ed0300c8 |
| test_project_pump_input_ready.InputReadyTests.test_03_release_vs_wire_loss | a127e83cc4cbb46544d604778fb2a726da6725b4c8e7cd63a3c4f62a71ced330 |
| test_project_pump_input_ready.InputReadyTests.test_04_old_lane_concurrency_and_sticky | dba6e87f3da8ef4a19379fb4e3167a6fb7ee2896a7b733d0eac9d5d14a630523 |
| test_project_pump_input_ready.InputReadyTests.test_05_revision_and_digest_drift | 9ab9f9ad6464154ac12f5f6fed44a27a792949b1c83feec9c420c23cf7bc8c78 |
| test_project_pump_input_ready.InputReadyTests.test_06_stop_and_expiry | 7bfb79fd0daa1c2c4ba46bf3707fac0f8fda05afe318bf02a6c54b6e00e0bcaa |
| test_project_pump_input_ready.InputReadyTests.test_07_consume_loss_exception | cfb28517b944ee9fda5516f17269743f5f9db4eb17a77cf18cc3098657834ab5 |
| test_project_pump_input_ready.InputReadyTests.test_08_file_collision_after_claim | faef5bf6f3d9e58edda0b2c6be9b1a47dcf7609a82846682fde96b58e01d8a14 |
| test_project_pump_input_ready.InputReadyTests.test_09_commit_or_reader_exit_loss | 1c16428f9d9e11d6756fb56a5ca75b374bef61cc312edbc93686a91dafd3b137 |
| test_project_pump_input_ready.InputReadyTests.test_10_duplicate_restart_no_adoption | e09f51f1335be92f87b117ed6c1783cba23c39bf753f070740386c53e8d986f4 |
| test_project_pump_input_ready.InputReadyTests.test_11_no_further_authority | 0ec0dafa2ce0245569d1e60e143b8966aa3a0d1b9ee1f089a14893ebf9e79fd5 |
| test_project_pump_input_ready.InputReadyTests.test_12_release_holds_no_adoption | abcdfbf0aa2e6d06bde2dfc273b65e4d8577853d3eabbd8494d0f5e7889e40bd |
| test_project_pump_input_ready.InputReadyTests.test_13_phase_and_direct_reader | 1d00098303213a5eff648150ae4407156a62ad8fdcf3e22a3516c30bdaa9086f |
| test_project_pump_input_ready.InputReadyTests.test_14_consume_exception | bc1bd531b23be6e4723a32f9e4e6511cb3d945e35678a4b3f6173cb2b1b0f8b2 |
| test_project_pump_input_ready.InputReadyTests.test_15_claim_commit_loss | 831f2f75314abb2d0260577c26fc4d8c76a9622a25b712a2e01bf9b6db5bbb54 |
| test_project_pump_input_ready.InputReadyTests.test_16_checked_exit_loss | 2b44a5fca90cecfede5d3ff878e91110f408f40e08bcfc81f6b891d7332b617a |
| test_project_pump_input_ready.InputReadyTests.test_17_expiry_and_mixed | 7c3db8cf180fee9f0840f9bac01573ac0c792543b56633755a8eeff9e417b7e3 |
| test_project_pump_input_ready.InputReadySchemaTests.test_01_third_shape | 0c9734feb944ed55b7278f1616ba13a3586aeb4f9b1b5499743b7803fb734b98 |
| test_project_pump_input_http.InputHTTPTests.test_h01_actual_get_post_get | 2679262b54faae65f13ab604fac5af9eee771c34490c10b4836549e0d0a1a530 |
| test_project_pump_input_http.InputHTTPTests.test_h07_export_refusal_after_commit | 373e0dfa068bf440d10ec09ba8e8bedff35683b45f17ba5b8473b4e2080edfc2 |
| test_project_pump_input_http.InputHTTPTests.test_h11_release_checked_read_exit_loss | ac7388d3c538d3993cd1ac4808efb532cc6ff0df42713b0d595727d30ba7e6d1 |
| test_project_pump_input_http.InputHTTPTests.test_h12_actual_wire_loss_no_second_response | dda6672465b171b4ea4cdc5835fba824c76e37d3855a7b8b1966c68793f4956c |
| test_project_pump_input_http.InputHTTPTests.test_h03_auth_framing_stop_before_io | fa688ed8a70fbe2c0887dd5af8b1cd3b86d72bcb9942b8751ff394f6bcc5872a |
| test_project_pump_input_http.InputHTTPBTests.test_h01_actual_get_post_get | d1553788ef13f20797410c2edc354026b9eb0c937b555bc94483a7df0868af45 |
| test_project_pump_input_presentation.InputPresentationTests.test_p01_actual_old_new_metadata | 1979e0459d0744763a28b5f2e104c197b33df6ed412fe0e9f836b98904b3f1d8 |
| test_project_pump_input_presentation.InputPresentationTests.test_p02_phase_lock_and_expiry | f26c8725d892d910b11881ccfbd1c3266505ffa90c947bb1333dab27221eb964 |
| test_project_pump_input_presentation.InputPresentationTests.test_p03_orphan_and_mixed_sticky | c4448ce11cf4781de7fc1d803e50378d62645d704f7209aa0ece50c6c97fc4f6 |
| test_project_pump_input_presentation.InputPresentationTests.test_p04_late_pair_drift_after_template | 75077c58bbadc2d03e2fe6176820c60ed6d05bbe0ada0379edf2b0200cc60a2f |
| test_project_pump_input_presentation.InputPresentationTests.test_p05_anchor_stop_no_content | ef52d80fa27f033934deba4a7822e603fd42f0fbccd90033abfb7343ee331d43 |
| test_project_pump_input_presentation.InputPresentationBTests.test_p01_actual_old_new_metadata | 9f13e2da5688359c049a288cd85c49036127ea25814b985ab59de9ee7801bc7e |
| test_project_pump_input_cas.CASTests.test_c03_generic_metadata_and_orphan_deny | d48843987d81d364b2f23e197c6c13fa9561f7014181cd4c20e24fb41a837b73 |
| test_project_pump_input_cas.CASTests.test_c04_same_revision_drift_at_actual_writer | ce9c6740d744fbf0657a87d33d0faf05335c635378600406b9647755defa5ee8 |
| test_project_pump_input_cas.CASTests.test_c09_commit_return_loss | 0aa681c9867dbee8a7b39f6e43bf39736c7bacd3660c018b2eab79f00922ae61 |
| test_project_pump_input_cas.CASTests.test_c13_unbound_writer_prevents_registration | 88488fd6ca643cb2e41e4293238b247544971cd96410bb800adb8001e96b9d7f |
| test_project_pump_input.SiblingReadyTests.test_09_input_orphan_denies_handoff_sticky | 506831717ac8cd0ead5bc88ea39ab22e16e97ebcbebff4cb75c7609f61bf89c6 |
| test_project_mission_pump_claim.PumpReadyTests.test_01_ready | 38b517d608be4696fbfd550cb173d3673776bfbcb1688aff4be1b8a3dc7fa191 |
| test_project_mission_pump_claim.PumpReadyTests.test_02_foreign_and_raw | a503ec20d2f4cd800de9cea044c2c605ff441e9899950c4da28ae73eff8cabba |
| test_project_mission_pump_claim.PumpReadyTests.test_06_publish_readback_loss | e670d74d25c6baf1a73b51c008e9dfbe931a164d57a1256f3599d3cdc1538b17 |
| test_project_mission_pump_claim.PumpReadyTests.test_07_direct_host_writer_and_unknown_phase | f7db87f3bbc8c3edc8b0dc06208507185a5df4d78d7aedbf232e67f3f8e84669 |
| test_project_mission_pump_claim.PumpReadyTests.test_08_consumption_loss_poison | df9db009663f0cab51691e317d2897569432227784d222c2fde28f45a740b18b |
| test_project_mission_pump_claim.PumpReadyTests.test_09_consumption_exception_poison | d14f5784ef3e6214aa63e3fa92253c720d4d8cac19461a97db87af6a677efd97 |
| test_project_mission_pump_claim.PumpReadyTests.test_10_consumption_stop_poison | 4cc7cee07c21fb24e4ff15b00866cb796f7bfb4178e6662553376f02b290dc4b |
| test_project_mission_pump_claim.PumpReadyBTests.test_01_ready | e2092077033381b549adba29c35d174345d25cd3d0cd201ecd89fda43fce236e |
| test_project_pump_input_presentation.SiblingResultTests.test_f01_input_orphan_denies_result_before_owner | b197ae5ba98655e42ff330d307f75fb5716d8634d42e6d982772633fe3a60e10 |

New negative coverage: foreign no owner/SQL; actual wire loss after release then explicit matching GET; actual export refusal HOLD/poison no adoption; live old direct reader ticket/phase lock/raw metadata BEGIN before cutover denied, older connection rejected after; stale same-rev view; STOP after consume, invalid/lost/raised consent; exclusive folder collision retains claim and sentinel; actual claim/publication commit-return loss and checked read exit loss preserve durable evidence but no positive receipt; duplicate/alias/ambient refusal, mixed/orphan sticky, expired permit, nested prepare/read/raw connections denied. Pre-STOP/expired/malformed physical/native restart not a real OS experiment. Existing old F01 preserved, no original oracle edits. Further live model/provider/native/browser/START, actual parameter computation through transitioned pin, new historical/claim/run path, network/payment/main/CI/repin NOT_RUN/HOLD. NZ540 historical HTTP B HOLD, B467 HOLD, I6 UNKNOWN/HOLD NO_REPLAY.

## Final changed source Git blobs
- `project_pump_input_http.py` `25579ec17b67f922126915be4c662148d6dddb9d`
- `tests/test_project_pump_input_ready.py` `de620a55a7b064aef3c0b91304dd674effe210a6`
- `project_goal_preflight.py` `e69febb9da7f3f3776400b3ccff9e971231ba241`
- `project_pump_input_ready.py` `5b9555e9d12f1c6879fe5354b86286e75d7dd26d`
- `project_pump_input.py` `97411d0ef915980adb15ce8c0b43109676eb2822`
- `project_mission_handoff.py` `d23519f2c787914e3cece6d4f6e430d39a0a840e`
- `security_state.py` `bbe1f1714929a812af368e3d8280fc4e2def9b0b`
- `project_mission_execution.py` `9366b4628620a4c2606d2cc8a12529aa47447627`
