# NZ452 — I2 exact project and scoped-memory integration

**EXACT_DONOR_CANDIDATE / SCOPED_SAFETY_EVIDENCE / RAW_REGRESSION_HOLD / NO_I3_APPROVAL.** 2026-12-27. Learning OFF · Restricted · Free-only · Decision2 OFF.

Operator GO 08:21 (Romania) for isolated sequential integration. Exact accepted I1 `f2384b09429b0acf5e09fcfa9ba66f44e5ef2516`, tree `1b669bf8827c58739b2af1098fae6ec682a4323b` (272 blobs). NZ450 inventory `818088ba3b0454badf840bd634374941819d5f36`, doc blob `d65d909578fa487d48c9454613305f0ca7332dec`. I1 19 donor blobs and its evidence retained exactly, including raw H04 fixture HOLD.

## Scope and Git evidence

Recomputed exact compares plus full recursive nontruncated tree deltas:
- I1 vs P `12bd606b4cddc9fc9252fff621d5f62bac2ac730`, P tree `42239e4b8f5b5ad7c3c1aed154f72fd7aa3c14ef`: merge base frozen `f535ecdf9f92dab36965cf6942ca76a710a730e5`, P ahead20/behind1, 32 paths (26 A/6 M).
- I1 vs M `7a94f9d17d23e56e9084d0d7f7eb18e5515a7afb`, M tree `0782f32134baaa7f0f13a15d926e6f72ce10ab96`: actual merge base frozen, 22 paths, not wholesale imported.
- P vs M real common ancestor `b88d4a37a9c3ea47108970e6f4b83432ded18aaa` tree `b3c4d0989fb3f978d6983006eb0329fe7d20a012`; M ahead2/behind6, exactly four M-only paths (3 A/1 M). Shared ancestor delta blobs identical in both donors. Project owner and state schema taken once from P. No I1 path collision.

36 disjoint exact donor paths, 29 A/7 M. The sole extra addition is this evidence document. 265/265 unchanged I1 base blobs. No merge/cherry-pick, no source changes or additional runtime wiring. No continuation/scanner/demo code integration; tools/project_fixture_demo.py is P's isolated POSIX checker, not NZ390 launcher. Project actual app remains default OFF, native/live mode and migration HOLD. Bounded schema2 fixture only with single shared anchor, explicit one-use approval, 4MiB/4,812,154 canonical cap; no new authority or global fallback.

| Donor | Status | Path | Exact donor Git blob |
|---|---|---|---|
| P | M | `app.py` | `6b948e488ea88b1426c5d99489345f98f473f519` |
| P | A | `docs/architecture/NZ367-PROJECT-SCOPE-CONTRACT.md` | `d88588198b55e6abd4843d94d0d8076f80424949` |
| M | A | `docs/architecture/NZ432-PROJECT-MEMORY-SCOPE.md` | `e0227f5188e3b9c7e1e65ca05781df49836adf85` |
| P | A | `docs/design/NZ366-PROJECT-CONVERSATION-UX.md` | `8f46828579a74b74c49bb05ce1b144beea84ad29` |
| P | A | `docs/security/NZ391-PROJECT-METADATA-INTEGRITY-CONTRACT.md` | `d49cdaca521072f48af9bef24f73167f82ec367b` |
| P | A | `docs/security/NZ400-NATIVE-INTEGRITY-REPRODUCTION.md` | `2e6ac590119a0356b67be79b14e0dfeded75501e` |
| P | A | `docs/security/NZ403-STOP-PERSISTENCE-FEASIBILITY.md` | `c02ae3e0a49d9b849384aba28857bc2d597f5eaa` |
| P | A | `docs/security/NZ406-STOP-PERSISTENCE-4MIB.md` | `8f0c186ebcbc0bc39bcf0a4391cdd06ffb304b22` |
| P | A | `docs/security/NZ408-BOUNDED-PROJECT-METADATA-POLICY.md` | `a0c88a6e7bf3c8d13aaf5726188b5c445c0dbb82` |
| P | A | `docs/security/NZ417-NATIVE-BOUNDED-METADATA-ENVELOPE.md` | `6d908ef06640c1232a202fe11ab3f67027c7bd14` |
| P | A | `docs/security/NZ420-NATIVE-BOUNDED-ENVELOPE.md` | `7e9d8bd606c409ae1896565cca33e33e505d437f` |
| P | A | `docs/security/NZ433-PROJECT-HTTP-STATIC-REVIEW.md` | `32942ef412b1d9c334e05c4336f399f3891d734c` |
| P | A | `docs/security/NZ438-PROJECT-UI-STATIC-REVIEW.md` | `13077acea590aa9f883506b85029058000a3fe38` |
| P | A | `docs/security/NZ442-PROJECT-FIXTURE-DEMO-SETUP.md` | `14d60131c2c0008db19f5d00b57ab33737304b7b` |
| P | A | `docs/security/NZ442-PROJECT-FIXTURE-DEMO-STATIC-REVIEW.md` | `b1e09ca7b11d2c57a8cd9c5786ced41c52d166bc` |
| P | M | `http_routes.py` | `7df0af57e218778737ee7ca5a2be6e2035273a3d` |
| M | A | `project_memory_scope.py` | `fd6a2c41aacdbfc0622cadf03d2735dab85a19b2` |
| P | A | `project_native_transaction_owner.py` | `4e327f32b1645d100859ac8d341577aaeb4f9d8d` |
| P | A | `project_read_only_http.py` | `5c0f95a40e11a9dbea9395722f7e5a68f111199f` |
| P | A | `project_scope_adapter.py` | `964e0acaab1ad7903fda97d1b7cefb2984043e21` |
| P | A | `project_scope.py` | `0fe86aebfed13249337caf56d4385e40f1ca17f4` |
| P | M | `security_state.py` | `8b301a204de10fe54265f380cbfb390ccd92780b` |
| M | M | `semantic_memory.py` | `6755481cdb93314ff20b922976161c90a8dec345` |
| P | M | `static/index.html` | `39dc1c08336ca60d59d0391a2b959678b60ec787` |
| P | M | `static/style.css` | `5b638124e5b1b13b3485629f39201512bdf49ff4` |
| P | M | `static/ui.js` | `31d97ae0019dab7ca764387c02845e9acceb49b7` |
| P | A | `tests/test_project_fixture_demo.py` | `ef061ee148ed92256f44f95703e49092ca75dee2` |
| M | A | `tests/test_project_memory_scope.py` | `323b3091f28e2a700c3d1e9f3ba483489e85d565` |
| P | A | `tests/test_project_metadata_bounds.py` | `6c4eb96db1bc4b33562155f050215b2ee6a8eeea` |
| P | A | `tests/test_project_metadata_integrity.py` | `cee1f6657a01b98ac1e56b2ad94626a7deca3aa8` |
| P | A | `tests/test_project_native_transaction_owner.py` | `c1c94b39071cdc5b18d3c537942bb6eb6fc77e68` |
| P | A | `tests/test_project_read_only_http.py` | `2a0a20f86661a01b70a2f552f027c511bbc794f6` |
| P | A | `tests/test_project_read_only_ui.cjs` | `0de11714f11c27f3456181e78e1593c514c720ba` |
| P | A | `tests/test_project_scope_adapter.py` | `0236006dde8d554bae6c12bbb85a40c1fcb077e7` |
| P | A | `tests/test_project_scope.py` | `19787eff312954dfe775a9725b648b6243cd40e3` |
| P | A | `tools/project_fixture_demo.py` | `ecedf2fa79bc20afbf6f8aea3b220882fb117f2f` |

## Actual qualification, exact source and fixture isolation

131 relevant public source/test/data/doc blobs staged in a private Linux temp checkout subset, including all 36 donor blobs and unchanged I1 donor bytes. Git blob hashes checked individually before and after all tests. Python 3.12.16 / SQLite 3.55.0; Node v24.24.0. Python command template:
`env -i PATH=/usr/local/bin:/usr/bin:/bin LC_ALL=C.UTF-8 TMPDIR="$PWD/runs" RSA_DATA="$PWD/runs/bootstrap" NAZERA_SESSION_POLICY=restricted timeout 90s python -I -S -B guard.py <selector>`
Actual installed sandbox interpreter; umask077, CPU80/85s, AS512MiB, file32MiB. Exact source-only import, descriptor-aware fixture IO, no credential registry or live root, blocked socket/DNS/network/OS execution/native dynamic calls, 15 expected negative audit controls per campaign. Actual code, actual temp SQLite and POSIX fixture locks; mock socketless Handler / in-memory root and export boundary. Test synthetic credentials absence bootstrap only where legacy modules import engine; one stub call per relevant process, no actual credential source, no key. Dummy providers.sqlite in RELATED legacy schema test and storage fixture is synthetic test data with no provider transport or real credential registry.

Initial guard diagnostics were recorded, not silently counted as clean passes: current-process ctypes stdlib import raised a denied dlopen(None) across six groups; exact G1 RELATED providers.sqlite synthetic path denied; raw legacy subprocess requests refused before launch. The corrected harness preloads trusted stdlib ctypes on Linux, still denies later native library/dlsym/OS effects, permits only exact G1 disposable synthetic DB path, and separately permits **only the three literal original test child code bodies**, verified by independent AST extraction from unchanged source, under the same isolated child guard. No arbitrary subprocess path, command, argument or environment. Parent starts guarded fixed child in sandbox, never local PC. Child preflight patches session_paths to fail before app imports, no product start/listener. Original profile ownership launches benign operator-slot fixture and contender; actual isolated POSIX process lock only. Verified 4/4 child audit readings: 15 expected controls each, zero unexpected; actual credential accesses zero, child audit SHA256 `142d285a16693120fca983d141b5dc030dc5d17d5f44fbd1e7af17e87d8f476a`. No source/oracle edits or favorable exception substitution.

### Final focal campaign (distinct class-qualified entries)

| Exact selector | Entered | PASS | FAIL | ERROR | SKIP | Exit | seconds | Transcript SHA256 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| test_project_scope.Tests | 37 | 37 | 0 | 0 | 0 | 0 | 0.270 | `39c48610249a306332cf73f7cc6757ae6289de1a44ddc364b1f0c48ffd61392c` |
| test_project_scope_adapter.Tests | 26 | 25 | 1 | 0 | 0 | 1 | 2.242 | `537d9af9721b6860bceb71e90eb61511f707a5cd50573625ed4fee606e128a24` |
| test_project_native_transaction_owner.NativeTests | 17 | 0 | 0 | 0 | 17 | 0 | 0.000 | `320b185004721f240791d1307cc8ec880253871f5029c735417153cbb940c2d2` |
| test_project_metadata_integrity.IntegrityTests | 31 | 31 | 0 | 0 | 0 | 0 | 2.028 | `926c10eb1e1509d100740693e2ef0807800218c0fff6420e69fecec6daf4a0bb` |
| test_project_metadata_bounds.BoundsTests | 23 | 23 | 0 | 0 | 0 | 0 | 3.959 | `8851e300a18ebab0379b7941f5739b95bc957cbfb3f5440136e8e9ca23198fe4` |
| test_project_read_only_http.ProjectReadOnlyTests | 20 | 20 | 0 | 0 | 0 | 0 | 1.700 | `ea293a2f8dcef5c15a1ff192d4be43cd9afff92619dcc75d9d8775610411edbd` |
| test_project_fixture_demo.ProjectFixtureDemoTests | 14 | 14 | 0 | 0 | 0 | 0 | 1.020 | `636af22d2036029f4f6a1986e58eaf1e1e7748447ac753170dd736a7de666d38` |
| test_project_memory_scope.ProjectMemoryTests | 27 | 27 | 0 | 0 | 0 | 0 | 1.072 | `212a1a87598913af66a390c7b64efef9fa4f0aa69c0408d413253c4cea68da45` |
| test_stop_admission.StopAdmission | 22 | 22 | 0 | 0 | 0 | 0 | 0.562 | `38ac7f5344064db0151be45db5cfb76907b6fce18689f228bb4843f32f766f9d` |
| test_operator_pairing.Pairing (includes 22 inherited STOP bodies) | 40 | 37 | 3 | 0 | 0 | 1 | 0.902 | `3ae2fea7350bc8db15dccd96561ca41912564a9c36614987377eac2ac7d4077c` |
| test_security_state_recovery.RecoveryAnchorTests | 5 | 4 | 1 | 0 | 0 | 1 | 0.075 | `6efc0d2778cfae5011bc92348b1495ba36d07d0daed0550d8a3a30f51bdd332a` |
| test_storage_paths | 19 | 17 | 0 | 0 | 2 | 0 | 0.156 | `2e7b4a3fc7a5baf999b79de419e3c2c76bf2e39f4591ba60ecde730d380a817e` |
| test_profile_ownership.ProfileOwnershipTests | 1 | 1 | 0 | 0 | 0 | 0 | 0.683 | `ed0472ece1ff48c9e5ec43fb2460fc5e8fa7f50da0cd1f674df0aed5562e5b2c` |

282 class-qualified entries: 258 PASS / 5 FAIL / 0 ERROR / 19 native/platform SKIP (NOT_RUN). Deduplicate 22 inherited STOP bodies from Pairing: 260 distinct method bodies, 239 bodies positive in at least one original applicable fixture, two still fail their exact assertions and 19 NOT_RUN; do not sum overlapping class variants as unique evidence. All 18 original pairing methods passed; all 22 original STOP methods passed (in their own correct fixture). No overall green claim. Final listed groups zero unexpected guard refusals; known preliminary guard-denied attempts produced no forbidden effect. See separate statuses below.

### Independent affected I1 interaction campaigns (same combined sources, no old source changes)
Changed security_state/application/UI warrant these original focal regressions; no broad retest of unchanged skills or raw legacy fixture. All zero FAIL/ERROR/SKIP, exit 0.
| Selector | PASS | seconds | Transcript SHA256 |
|---|---:|---:|---|
| test_nz262_revision.Revision (F01/F02 entered) | 18 | 4.632 | `f90307ecf62da909e4e1014b93de347ffa620fa0eb6b39f20c4ccaeb753f864c` |
| test_nz262_revision_extra.RevisionExtra | 4 | 1.151 | `529e7091978675566c1d46974bc96bec9ccae278d346e4d556117ebbac229c59` |
| test_research_report_sources.ResearchReportTests | 21 | 1.734 | `af44760f4e3db24efb0936a44825415bea321507d32039f6e9d1d2529c5eceaa` |
| test_isa_report_evidence.ISAReportTests | 19 | 1.908 | `eae191a4e775860c0b3dbcc09018bb03a12dc2836c0186217f9a85fec23638bc` |
| test_nz119_review_coverage | 26 | 1.075 | `05c92297d3dd441956773556159fd48bd18e1e2f5ec7ce45223998647ccf51c4` |
| test_artifact_provenance | 28 | 2.216 | `5b3d101d55b9e0615e479ecb10f715d2ea603ab9b9cd0b3d5b288fdee7d5d4fd` |
| test_crossref_metadata_evidence.FramedDisclosureFixture unchanged | 17 | 0.790 | `2867f4d65a652a6bcbdc6a900ae41fa04dcdc4bd4489665c85f61450923bf350` |

Separate Node VM (actual code source, numeric allowlist of test/static file reads; --permission, timeout30s, env -i, no real browser/server):
- test_project_read_only_ui.cjs 20/20 PASS, exit0, transcript `94bdc6a56be65f38426ee3ad10ca0652a71ae4fff80d465b5dff026fafbe70b6`.
- test_operator_pairing_ui.js one original VM script PASS, exit0, `4414a2f12c6136f13b1324ff1173d5ef96244a764f2a9b052509f87d5c52fbab`.
- test_nz262_revision_ui.js one original VM script PASS, exit0, `23bfecbf3a590223f1000c4c97e00249ddae983b4e78258bd0bc9a313a8aadc8`.
No fabricated combined historical test count.

## Exact raw failures, baseline comparison and bounded diagnostics

Pinned **P donor** independently staged (111 exact source blobs), same corrected guard and selectors. Candidate repeated unchanged donor/legacy failures; no new material source collision:
1. Adapter original duplicate-root race: candidate 25/26 (FAIL exact expected CONFLICT, observed STORE_ERROR). P donor 24/26 (same duplicate-root failure plus original CAS contention same STORE_ERROR), exit1. Both diagnose actual SQLite SQLITE_BUSY (5) at project_scope.py:233 BEGIN IMMEDIATE; exact donor code wraps it in fixed STORE_ERROR, not unsafe acceptance. Original assertion NOT relaxed. Separate read-only diagnostic after original failed method on **both** candidate and P: exactly one project committed, legacy snapshot equal, no open transaction. Candidate diagnostic exit1, P exit1, expected mismatch remains HOLD. No retry or duplicate/workspace mutation. CAS oracle passed in candidate full campaign; P baseline failure retained as contention variability. Not proof of availability under all schedules; separately authorized narrow fix/evidence needed if exact CONFLICT guaranteed behavior desired.
2. Pairing raw 37/40, P donor same 37/40 exit1. Inherited H02-01/08/14 expect authenticated synthetic STOP token, but Pairing.setUp explicitly clears _session_token to test pairing; actual 403 Token invalid. Original StopAdmission correct fixture passed all 22 and 18 original P methods passed. No oracle changes, no weakened authentication.
3. Recovery raw 4/5, P donor and I1 exact parent both 4/5 exit1, same test_stale_restore_cannot_erase_stop_or_external_identity assertion: `auth.status()['available']` is True vs expected False after stale restore. Actual startup_recover already denied; diagnostic returned stopped=True, available=True, real control() raises SecurityDenied. Thus stale display availability is an inherited mismatch, not accepted as a positive admission or proof of recovery; actual STOP and authority denial conserved. **HOLD status semantics**, no authorized fix here. No new effect.

Baseline transcript hashes: P adapter `2aad29b652d7fdafa7e7d8c8178ffb287aabf2d04b322ef19f2b1ef43923257b`, P pairing `13b3eb0193ce914cb7ed5ef5bc2c47086e1165e21df2cc1b559ee88ff4c71d4b`, P recovery `2784dc09e443e778cb5b8c58dd8f79901d95664137cd956517cfc91ba2234178`, I1 recovery `ff1268a1ad92b2a3eeda3efb23ff89f1fe54658228ff041466c201cb1053c13a`. Baseline manifest pre/post P 112/112 `a54eb2f1eb3e461fbeca4483dcc1d628eed2096d650a17997a4fae0576690ab1`, I1 67/67 `75f3408a09c467f0a386e66937d48adde5c039ab013a89e2febd8d447e8ccad4`. Candidate diagnostic race `6fdd2a9b50241f1c61a8f0a289d2886ce3349ab7389aa6ed86478e20d2e78a1b`, exact P diagnostic race `726cab639e7df6bc2735e7c34a8bd9046127b9aabb13f4a4d6df1a2cee905f96`; candidate stale status `a3e419e73f7767652dfa68eaa5d4a589e07024b6466e73798b0539620c08ebd6`. Diagnostic wrapper only observed original behavior; it neither changed an oracle nor converts FAIL to PASS.

### No extra ledger traversal, read-only scope and bounded STOP

Exact existing `test_precheck_cost_and_exact_independent_final_guard` passed. Separately replayed just that test with read-only ledger_v1 call spy on candidate and exact P donor: **43 calls in each, identical ordered component sequence** (2 enable, 23 metadata, 18 read) over complete same synthetic fixture; original metadata digest exact sequence six calls in bounded operation, positive final guard/readback. Candidate transcript `c18f010ee2ca51e7334c99b7e2b95cca0de1858f439e73736ab007903a6b069d`, P `a8799721543bf3c01165700dcc8178db94acad6917b923aec202da1b54cf056e`. No claim of global runtime latency or physical STOP SLA. One current test verified unchanged ledger/snapshot and exact global UTF8 cap. All 31 integrity, 23 bounds, 20 HTTP, 14 demo, 27 memory oracles positive: metadata/anchor tamper refusal, no repair, explicit bounded one-use mode, cross-owner denied before message content, exact read-only route, no mutation/global fallback, STOP same checked fixture DB, root/anchor/owner drift/lost read exit refusal, memory scope before open/content, one exact scoped SQL content projection mode=ro with pinned source and query, both stores rechecked before release. Legacy global status/read filters exclude project namespace, no actual embedding. Actual UI VM stale requests cleared and STOP reachable.

## Test manifest and preliminary evidence

Initial source/guard manifest 132/132 matched pre/post `6697f2ded1f3a385fc95942aae79405a20cf0d07299e5f8ad0bb202fbf79ef3c`, initial guard `8e21cf5990695f5280d767f4ec652169e4efb73027520c061af0e5ba44084461`.
Corrected source/guard manifest 132/132 matched `dd86e414afae4b833645453b1607f793a6013cf9c4e55c6cea4eb79a2d49e8e5`, guard `f9a0faaa2801b657cc16532995985b815f606a07e5616b369ece4f89208aeb45`; I1 interactions and Node pre/post same. Supplemental child-evidence manifest 133/133 `c30976dbab382d048a8bcdee085e91e8d7b3e711edc6cdc7b6b9b9f59c3c7c63`, final child guard `5648679a1089332c1a46b8e8ac11fe6710fca80bea7479ae786cfa3817958037`, diagnostic guard `c54b08f3081fba13db4b5a37f7ad57c77922a9100bb67804e10f0761dfaffd96`. Changes were to temporary harness only. All 131 actual staged Git source blobs checked again, 36/36 donor exact, 95/95 I1 subset exact. No post-test source change.

Initial results not counted again: scope 37 PASS unchanged; adapter 25 PASS/1 FAIL (same original reason); native 17 SKIP + guard refusal; integrity 30 PASS/1 ERROR (G1 dummy DB guard refusal); bounds23, HTTP20, demo14, memory27 PASS bodies but exit1 for trusted stdlib ctypes import refusal; stop22 PASS; pairing37/3 FAIL, recovery4/1 FAIL; storage16 PASS/1 ERROR/2 SKIP, ownership1 ERROR due strict subprocess guard. Each rejected audit action prevented before effect. Final corrected/child campaign results above, including re-run of storage/ownership with separately audited exact child body, no source changes or test weakening. Native Windows 17 + 2 platform storage cases remain NOT_RUN. No real credentials, provider, network, browser, native Windows, PC, install, CI, merge or activation. Real physical isolation, antirollback, SLA, live roots and project profile migration still HOLD.

**Disposition:** publish exact isolated I2 donor union for independent review with the raw adapter/recovery/Pairing inherited gaps explicitly HOLD; scoped bounded fixture safety, no additional ledger traversal, real STOP refusal and no scope widening actually demonstrated. No claim all tests passed, no authorization I3 or real use. Any material correction must be separately authorized; frozen I1 and donor paths not modified beyond exact union. `[skip ci]`.
