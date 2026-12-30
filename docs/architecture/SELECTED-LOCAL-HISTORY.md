# NZ580 — Selected LOCAL historical proof (H only)

**Scoped verdict: GO_SYNTHETIC_SELECTED_LOCAL_HISTORY / HOLD_ORIGINAL_OFF_AST / HOLD_LESSON_PREVIEW / HOLD_CLE_ADMISSION.** This is an opt-in, private synthetic historical source experiment. It does not qualify Learning, admission, live execution, or a general historical inspection port. The original complete OFF AST gate has a pre-existing, untouched scanner mismatch (see §5); it is not green and is not repaired here.

## 1. Scope and source identity

Single parent `8edc8fd849f04102dcaf41db3631be39d1685bdd`, base tree `b139d8f9a51a6c9800ddbcb2b390076ef8e823a0`; accepted source contract [NZ579](NZ579-SELECTED-LESSON-PREVIEW-CONTRACT.md), exact blob `354ce9c411d6dadbe2a92d8f87678ee34fbbdbc2`, §§2–4 and 6 H. The actual checkout was assembled from all 702 pinned blobs and independently checked against each Git blob digest and executable mode. All 36 contract source references match the original actual tree/content. Exactly one original modified, `project_mission_execution.py`, and three additions: `project_selected_local_history.py`, `tests/test_selected_local_history.py`, and this report. All other 701 originals including all old tests are byte-identical; 704 executing paths before adding this report, 705 final paths. No change to security_state, security_control, project_native_transaction_owner, core schema, catalogue, SQL authorizer, policies, grants, budget, producer, guard source or routes.

The original execution module changes are only four small hunks: typed private root recognition in _run_root (no recognition by _run_current); opt-in reservation before original local approval callbacks; capture from the already running original final checked reader; publication in the original finally after removing both pending/run entries. Ordinary callers do not import the new module. If the private module is explicitly loaded but no enrollment exists, a normally scoped original call still follows its original path; no public marker or route is added.

| Executing changed path | Git blob | SHA256 |
|---|---|---|
| project_selected_local_history.py | 51c25e3cb0cd21940a38c3d9a5a6d63f62b5d87b | 6106149124ecd74e79f9e7d79930d3041b003bbe8bc25159b1d439f57b1b0f29 |
| project_mission_execution.py | d6872e83b2f10b4a0bf6e19184ed8daf59125d6b | 38c63c095343424342d1bed48f6d6736a5e02535cdc08d4a8f680543b20af629 |
| tests/test_selected_local_history.py | 290a387e84d6d8891e2866f7473984cc6f64abe0 | 7e2c2aaa1f3c13de7b6c3560de8a37833fcb183982af51e855c31745bfedf505 |

## 2. Implemented H contract

* Origin: explicit independent EnrollmentOwner / frozen EnrollmentApproval binds the exact original LocalTurnBinding through LocalRunApproval, original RunOwner and exact independently bound synthetic guard. Enrollment is before the original claim/run while the original READY association exists. No adoption of any previous result. Strong bounded in-process registry (32 pins, retained IDs, no eviction/rebinding), exact original server marker pointers and additional private marker. The registry admits one original opt-in attempt; the origin reservation occurs before old owner callbacks. Observed marker loss, mix, owner or final-proof failure is sticky for this registry. No external callbacks or filesystem/SQL work under its bookkeeping lock.
* Actual original run: original one-shot consume/claim, original synthetic local route and memory-only transport, actual calculator, same original capture/seal/atomic paused cutoff. In the actual final checked reader, capture the immutable original closed state, pair/raw anchor, exact preparation/claim/run consent digest, EID/AID, original source, association, record, steps/action-folder identities, exact two receipt entries and original checked snapshots. Original positive _reader exit (including the original Store and host exit) must be observed before setting the closed flag. Publish only after original finally cleans _RUNS and _LOCAL_PENDING, original spent entries survive, no Store connection/lock is active, final anchor and independently observed original DB/profile/workspace/locks and complete root/files remain current. A failed publication after actual execution yields UNCERTAIN, not a second run or a rollback of the original effect. Private publication lookup takes the exact original independently enrolled object; neither a Receipt nor a serialized object is an enrollment.
* H: independent LocalHistoryOwner not an original role, new frozen LocalHistoryPermit with exact registered terminal object identity, same original ReadPermit pointer and fixed purpose SELECTED_LOCAL_ARITHMETIC_PREVIEW_V1, new unique read ID and same PID, bounded expiry <=120s, further bounded by original selected read/enrollment/claim/run/handoff envelope. Bind exact p/c/MID/revision before callbacks/root/content/SQL. Wrong scope, peer, purpose, original pointer, terminal pointer, and wrong owner type are refused before protected read; once exact slot is reserved, currentness/owner errors spend it. No read ID reuse or adoption. One active H object per pin, same thread, one historical operation, nested/concurrent duplicates deny; no registry lock across IO/callbacks. Original marker pointer set must remain exact. Loss observed on this private path is sticky even if restored.
* Reader: existing Store._transaction(write=False) and exact original host.read_transaction (mode=ro, query_only, DELETE, checked pair and positive host/Store lease exit) suffice for this LOCAL policy; their permissions and signatures are unchanged. The new _HistoricalLocal is accepted only at _run_root while its private exact active ticket points to the exact checked query-only HostConnection of the same original Store, pin and DB/pair. It is not a _Run or LocalRun and grants no writer, reserve, transport, resume, claim or generic root access. Existing local schema.state/phase closes the grant/revocation/activity, exact checkpoint, event order, selected row, claim/association and exact execution rows. Existing hand._selected verifies the current literal selected draft (not the preparation-only execution._selected, which disallows steps), original ReadPermit and owner/lease/root fences. _root and _verified use fixed association and exact identities; callbacks in the current owner/selected/directory checks cannot reenter the root ticket. Original joined SecurityControl.result_receipt on the exact calculator EID/AID/evidence, and original tools.verified_record on the same recorded item, read actual sealed files. Original _inventory, _check_pinned and safe.read_snapshot verify the bounded complete mission.md/root, steps, action directory, member digests, inode/size and original parent. The source schema itself already strictly verifies the original grant revoked=1, slot empty, one succeeded Director/one succeeded calculate and exactly seven events, and the bound terminal record. No new SQL statements that authorize effects; the old receipt primitive is used only within the new scoped read operation.
* Export: original real export_guard checked_bytes on the exact two actual snapshots, plus checked_record on their parsed bounded JSON. No reserialization is used as source evidence. Independently exact NZ576 SyntheticSecrets.known_secrets bound method on the real original module; actual dummy sentinel rejection before a run. Exact method/module and guard function identity checked across reads, originally approved dummy set only, no real registry or credential lookup. Repeat the entire anchored protected read and original receipt/record checks after guard, compare actual bytes to first checked read and original immutable publication, verify all root/files again, require positive host and Store exits and final callback-free original marker, guard, STOP, anchor and physical identity checks. SourceFacts is only a bounded private typed fact projection (no source bytes, arbitrary paths or reusable handle in that output). No lesson claim evaluation, candidate generation, UI, HTTP, LearningStore or CLE admission/use.
* One new H reservation is spent even on a lost exit, tamper or owner change. It returns None/HOLD without partial source, does not repair or permit retry. The private active ticket is removed at exit, spent/quarantine survives. Actual original run/claim one-use sets remain unchanged. No broadening of original result receipt authorization: the existing LOCAL query-only checked primitive is adequate; no changes to SC or host APIs.

## 3. Actual independent literal oracles and positive fixture

Fresh, nonroot, same original selected synthetic project/conversation/revision/pin/lease/DB and original root, with an equal-name peer. Original Director receives the fixed inert response using the original in-memory MemorySocket only (not real model, network or live inference). Actual original calculator produced 4.0, unit 1; exact original literal expression 2+2, not recomputed to supply an output. Original schema pins the seven events created → started → decision_started → decision_accepted → action_started → action_finished → paused; one Director row succeeded cleanup1, reserved1/32768 observed1/232 simulated transport1, and one calculator row succeeded cleanup1 observed0/0 transport0, effect/quota NULL, one sealed result_binding. Original grant revoked=1, empty activity. No finish/completed fabrication. The independent pre-existing literal digest oracles were compared **after** actual original capture; no golden byte substituted into the runtime.

| Actual sealed member | Bytes | SHA256 |
|---|---:|---|
| action.json | 192 | 114ed75dab37e83e738a6c1896ad0aaea26ed17ac784bce4693a7aa6f801c2d0 |
| result.txt | 154 | de46ac735ef58b7416d6722ea450091179ce6f6a48e8fd9f653003a39a38e430 |

H01 observed exactly two protected read exits and four actual original result_receipt calls (explicit receipt plus verified_record per pass). Actual source facts returned with operational_authority=False; producer called exactly once across original run and H; original run/claim consumes once each. Full DB bytes/inode/mode/mtime/ctime, anchor bytes/inode, independently recomputed ledger and metadata pair, selected and peer rows/draft/association, mission.md/root/steps/action folder and both actual sealed member bytes/inodes unchanged from after original execution to after H. No additional producer, Director, tool, event, execution, grant, reservation or wire. Old original local selector 01 separately verifies the exact original row counters/event sequence on its own fresh profile.

SourceFacts is not a CLE observation: the original PAUSED/revoked-grant evidence is not the legacy learning completed+finish+closure proof. Learning OFF remains unchanged; no new CLE imports or learning calls/store in the new code. The original existing inert budget hook is left unchanged, not promoted or used as a new authority. OFF runtime status was not queried through the learning host (outside H mandate). No mathematical reference validation/lesson preview or generalized learning. No operator data, credentials, actual provider/model/inference, live listener/HTTP, browser, native or Windows/WSL. No main/merge/CI/repin/activation; no new dispatch authority.

## 4. Negative oracles and limitations

H02 tests exact foreign p/c/MID/revision and equal-named peer, wrong purpose, distinct but equal original/terminal objects and wrong owner kind with zero owner/root/SQL spies; healthy exact scope may then perform the sole H operation. H03 tests prior actual unenrolled positive cannot be adopted, actual pre-dispatch failure and STOP, actual loss of checked original final closed-reader exit after one producer and paused/revoked/empty slot: no terminal despite original effect retained. H04 tests actual wrong result_receipt returned digest (fault after actual lookup), and actual tamper before original close leaves original unrevoked grant/activity, no terminal. H05 tests missing/restored and mixed markers, original owner callback reentry before old callbacks, sticky original missing marker before consume, wrong current observation, H same-thread reentry and simultaneous duplicate, and root callback reentry with actual original selected scope path. H06 tests replaced inode with same bytes, extra member, actual late source tamper, original parent replacement, changed synthetic guard binding and injected checked exit loss after actual checked context exit. H07 tests STOP first, after first verification and after second positive checked exit. All failure cases with possible effects retain the original one-shot state; negatives deliberately perturb only their own fresh synthetic fixture; no cleanup or replay on a lost result. Original selected local 01–08, old original claim scope/type/ambient/STOP and original PUMP scope/type regression bodies retained unchanged.

This is cooperating in-process nonroot POSIX only, bounded by existing original 5s calculate / 600s mission and independent permit expiries. No physical deadline termination guarantee, hostile same-UID Python memory mutation protection, cross-process persistent proof, DB+filesystem atomicity, generic path authority or recovery/adoption. Metadata/current latch/identity and exact owner ptr observations are checked at defined fences, not a guarantee of invisible transient changes between observations. H02 foreign/wrong type requests precede IO, while matched scope has an original anchor/identity precheck and independent owner/current selected root validation before scanning source. No native STOP/persistent STOP claim. Existing raw LOCAL owner diagnostic reads are unchanged; possession of that access is not this H proof. Old unrelated readers are not broadened. No V, policy reference, learning admission or user/client runtime.

## 5. Original OFF scanner residual (actual static check, not concealed)

The original test_OFF_R02_import_boundary body and exact original _scan_off_import_boundary helper were executed in an AST-only detached harness (extract original constant assignments, helper and test method via AST, without importing the original test module's eager learning_core import). It stopped on the unchanged original security_control.py: **AssertionError: security_control.py: unapproved CLE access cle_budget.reserve_execution in SecurityControl._reserve_checked** (scanner line 183, original test method line 332). Raw log SHA `7fdcbbb1d2a5f0b98e3db8ddb538074c55d873f498858b898ba457200add544b`, 1 static FAIL, 0 audit denials / 0 SQLite paths. Original security_control.py Git blob `be045b2144a85779b10e5e8f05ecfa6f6791ddc4` unchanged from the accepted base: this is a pre-existing static whitelist mismatch, not a new H import. No permission to alter that code or old test; no original full scanner retry or relabel. Separately run that exact original scanner on both final changed root code modules; both pass with zero product imports and no DB opens. The overall original OFF AST gate remains HOLD; separate corrective mandate/independent acceptance required before progressing V/CLE. OFF R01/R03 (listener/subprocess) NOT_RUN, out of scope.


## 6. Actual test campaign and raw evidence

Final worker Dot Linux/POSIX nonroot UID1000, isolated fresh synthetic fixture per selector; Python `-I -S -B`, env-i, umask077, 90s outer bound, exact one owned studio.sqlite path per runtime selector (original local nz508-* or focused original PUMP nz525-*), actual original read-only source tree. No provider/credentials/model/learning_core/learning host, actual API, OS socket/listener, native invocation, or product subprocess; external supervisor only. Runtime audit zero denials across all final 36 selectors, 24 new + 12 original focused regressions. Independent Azure verification NOT_RUN by worker. Original static scanner FAIL separately, changed-root scanner 2/2 PASS separately, not folded into the runtime total. Neither old full suite nor native/browser/START claims.

Exact pre/post actual executing source list (704 SHA256/mode/path entries) byte-identical:
`5866ab06cd3ccd279c427e40e03f5fac346c6cfadcca490b84a2b5889e19c64d`.
Original Git blob/mode/path list (702 entries): `c9056804d9aa8cff49125e96a8239dbd4a8416ee704fe2262baa544ed2008ca7`.
Final actual results JSON (sorted exact selector, seconds, raw SHA, label): `469728b7e0e7615e259c898d4d19c0c1ce1befb2d20c3060b5dc3ac86909e365`.
Guard script SHA256 `2f483659872a248d1b60248d0df431f9c6f3ab15de3f926c83ce735199749064`; external runner SHA `beb40612ec6b841b624695dc02e2e8972fc0f3850dfa0f75026687e0d94a3aad`.
Final changed-root OFF AST log SHA `04f006149d4d9a20b7c18a7962bcc7c432bd166b3dc87a0c4fe6456a064b2e21`, static helper harness SHA `e6234f50e775ba5cf9aa93611a823bfaa5b3771a3d6428e7960a90f6bb7c96ce`, 2 PASS, no product imports/DB opens.

Final actual per-selector logs below (all actual unittest 1 PASS, audit 0, owned SQLite paths 1). Prefix abbreviations: H = test_selected_local_history.HistoryTests; L = test_selected_local_turn_execution.SelectedLocalTests; C = test_project_mission_local_turn.LocalClaimTests; P = test_selected_pump_historical.PumpHistoricalTests. No private selection IDs or raw source content in this public report. Each row hashes the exact raw stdout+stderr bytes including test output and audit footer; elapsed seconds are actual unittest reported times.

| Selector | seconds | Raw SHA256 |
|---|---:|---|
| C.test_02_wrong_scope_model_and_old_type | 0.452 | `9c343a764bf5bcaa85a7b59902fc020e518dcbbb934514d054caffb10ef8b8dd` |
| C.test_03_no_public_or_ambient_dispatch | 0.637 | `73fd2652347304004bd345a3c553996a46b479af9ed4c51ac67807477df90bcd` |
| C.test_05_stop_before_claim | 0.453 | `8923135d938c1bf3c73543b514651446a1d994f6cdc64f295fc350a39a5feff0` |
| H.test_h01_actual_history | 8.620 | `fbd7cc55f32dcd13d98321faa8f61d3b4e51b9f66146033b2c40c5bb7ed8241b` |
| H.test_h02_wrong_scope_before_io | 8.125 | `1e5aadf1f93987bbca63d350f83c379b1871e3ee0ed3ea167ee672fe96750c9a` |
| H.test_h03_failed_closure | 0.977 | `6b16e0c239fd775352c9e9fadfc0ec9eadca0c6802d86bc2123449fe5dae85b8` |
| H.test_h03_loss_after_original_closed_reader | 8.741 | `05316cf49e55cbf4a7203e25ee164bd09623c62fa507277e0493709bb60be889` |
| H.test_h03_no_adoption_unenrolled | 7.864 | `3d4e05f9ad38325a3fb0a0c315f6be99f006a98afa3eac90b6f02d316bb056d1` |
| H.test_h03_stop_before_run | 0.392 | `1de6ced7b09cc977e01588ea34bb8c304bb7f9e38890609aa5c976c94a9908b7` |
| H.test_h04_actual_unrevoked_slot_no_history | 9.159 | `88587b71c57ee761ad21a9315cbd84995bb5d1f99762c673e670203dd125c19f` |
| H.test_h04_forged_receipt | 7.833 | `867dc64fdf8d477ff8c1627706510d80cbb01c4c6337935aee2dcabbd997fb74` |
| H.test_h05_marker_loss_sticky | 8.362 | `190ab9d4ed495f8981e1d02ee013d3cb6cfeeaed161cb291a5120b78b3b5fca7` |
| H.test_h05_mixed_marker | 9.786 | `34badf2dd9d0360fb659de7e6ffec9f47a4ebff89c4172467ec7725d477879e4` |
| H.test_h05_origin_missing_marker_sticky | 0.485 | `5287b3b71dddbe2bd5d552edfe489ba7f2fc5cdc1946c82b600bbfa0b874900f` |
| H.test_h05_origin_reentry_before_old_owner | 8.469 | `204d69ece59e5695fa2ab1753cba4deac66615a57909e3f2fc17cc845585ac7a` |
| H.test_h05_owner_loss | 7.941 | `6baa0c83ac4e7e231de6c62ebb03e833c242ae4fa4b80527dd70674deea8f30d` |
| H.test_h05_reentry_and_race | 9.196 | `72f30c4bfefa5cf0666768c89027ad03d9bde60aa96547dbf4c3c9470f23d858` |
| H.test_h05_root_callback_reentry_denied | 8.422 | `13a127288499ccfc3812e5a062b9ad2813c1019b445e137fb8ebca80569d7ce3` |
| H.test_h06_checked_exit_loss | 7.576 | `57324461feba669ca5dc35087968f4dd8fe26b72d63cbcd6b9d197a9cc6f67d5` |
| H.test_h06_extra_inventory | 8.299 | `53ab7f86bdf59e686fb531f31fe99226b064563d0521873a8c98c3040f92a1fe` |
| H.test_h06_guard_binding_loss | 7.895 | `0c9e423db8efef18728f39c34ed536832124113d53f6174ddc6dc6d08d5087f7` |
| H.test_h06_late_tamper | 8.286 | `ffb72057d34a87f6997dd75df265b0083dbc398fa2c949b92aaaf6a501927513` |
| H.test_h06_parent_replacement | 7.255 | `d6ffa7c733a05d871a6c5bb41d14c1e265f960b60c61d82cfade664e06330f23` |
| H.test_h06_same_bytes_new_inode | 7.542 | `b5aa30e004c19848a754831cb45b022f37a845a2ead591cec760717a6d2f5c75` |
| H.test_h07_stop_after_second_checked_exit | 8.252 | `55cd9ea7463fe1ffaa842c5c88061e98394fc8399a67e806ec2de63242994558` |
| H.test_h07_stop_first | 8.325 | `3bb3d4167e903f838227b693e78bc73c0cbc1dd75ef3256307163a41dfd0397d` |
| H.test_h07_stop_late | 7.951 | `5a512e303fd959816f84f4cadc6a0e94e303630d1646db6dadbe264e19be179d` |
| L.test_01_actual_selected_local | 8.052 | `cbc5c37709599a9a766c74e9eedf89ac8590500ed4e6bb10541c02ce14fe9e52` |
| L.test_02_invalid_model_response | 5.172 | `d27b352d27c41831af4cbc14dfe38029d7963adabec0a834e4e91e19be24606a` |
| L.test_03_stale_proof | 0.465 | `ec94e61031a77dcdbc021ceb5c58996281dbae0da0eaebbab29fb10bde3e0e2c` |
| L.test_04_context_denial | 1.155 | `e1cf0bc19e1177b01d5d0f3fb26ee975948d58aeddb4520068444f20d3084db6` |
| L.test_05_stop_after_first_byte | 4.515 | `8013a8a9d13596c422b49d7a54a4ebb069766a011c9dcb7687fe06a51bd41888` |
| L.test_06_prompt_proof_mismatch | 1.253 | `764eab20782999029c8598478834f3a76742b4e85548dda0f18c97afddca7cc4` |
| L.test_07_tamper_before_close | 7.629 | `dca5d1672deea125aebaa4bd4483259348e1266be50902103b3329996595fdf0` |
| L.test_08_invalid_usage | 5.394 | `fbc3098c7aaeddbc81c074d761902e041d1b9710d9ae668642d20a333782945d` |
| P.test_h02_wrong_scope_before_owner_io | 4.136 | `71421b0e03106a1f956537f564d9070c0850a5aaad3ad31a5fc77dafecc8db11` |


Preliminary evidence preserved separately, not counted in the final 36: an initial isolated H01 PASS before final physical identity tightening; then 32/32 runtime selectors passed on the first revised source (20 H + 12 originals). Before final publication, static review tightened origin reservation before original callbacks, exact terminal lookup without dereferencing forged content, and private root callback reentry. Four additional actual targeted tests and all final selectors were run with the final exact executing source in **new distinct disposable processes/pins**, not replay/adoption of any original mission/uncertain profile. Preliminary source manifest SHA `87a2e9090e011c8daf73478279399c0aa15c0267f711172b55e79e33e31f73b6`; the initial isolated H01 used earlier draft source. Raw log hashes retained:
| Preliminary selector | Raw SHA256 |
|---|---|
| h01 / H.test_h01_actual_history | `4bd9fcdb90ae814cc4afef6f819a371e8a3dc8c71ed200d89d86d4a842f94528` |
| final-h01 / H.test_h01_actual_history | `2c1e82f461930a02e8860603f78af388ee53733d138879f6b848b43a7339ad41` |
| h-neg-19 / H.test_h07_stop_after_second_checked_exit | `864eb80086f7bad08c32e8e05d2bdee224c0529c70c18823c305aac420b4a1f1` |
| h-neg-18 / H.test_h06_parent_replacement | `4d111e3f5646dbf92b91dc8b4b7cb185deda3a1cda7b756c24811e0e3ea3bf40` |
| h-neg-17 / H.test_h03_loss_after_original_closed_reader | `996ac63730a3982f18074261947765e21aca6c71df8a087590a392901cbb0da6` |
| h-neg-16 / H.test_h07_stop_late | `8477d5f07a7ccebbba5d043f1d91d461f903de6c3d8811e38fdbecafcf7d2b8f` |
| h-neg-15 / H.test_h07_stop_first | `362a40a9e1d346a3876ce2d34a46eaf9df0349e1692550ab34cbca1c3eadabbe` |
| h-neg-14 / H.test_h06_guard_binding_loss | `4a0ff56995b0b5ae1abe6a987de16868a12a5099ea8e9102a2760f6986cc1eaa` |
| h-neg-13 / H.test_h06_checked_exit_loss | `db293597599155cbc9b0241d1f6c966adc95a65a49964f920ee5dc60d5284656` |
| h-neg-12 / H.test_h06_late_tamper | `46f1e5be1d354b10ef4d851f2454c4940601dee9d149cf1318a3fe5e983a3ef5` |
| h-neg-11 / H.test_h06_extra_inventory | `21c807b583c956db98290ba47c9b7d23eb476c85ea0ff04e4be33a43c8beb39f` |
| h-neg-10 / H.test_h06_same_bytes_new_inode | `e8c4deefd6da010ee97a2a125cfb69c5800efae72b8e963bf542ce86bd58274c` |
| h-neg-9 / H.test_h05_owner_loss | `94b541ad3ed015908e712d6285c814feba7c766e068ca1152452f1444d99752a` |
| h-neg-8 / H.test_h05_reentry_and_race | `577acf29bad0d0aacb9935537adf3c706d4a2ac587ab55768e3aff0cc65e1cf2` |
| h-neg-7 / H.test_h05_mixed_marker | `1e58c564b9e55d42e9a3ac501ee90fc420ae6e41fde3d42a5e05fd22a155ff42` |
| h-neg-6 / H.test_h05_marker_loss_sticky | `f8c0788587ee929ea85d37a6e1cd9f73743f4e162afb26ca9ff0f028f2d7701f` |
| h-neg-5 / H.test_h04_forged_receipt | `630463327e93a283d74b4ea3399542e123c954cb1fb18ce1d1b01d5bf6dec2be` |
| h-neg-4 / H.test_h03_stop_before_run | `506fa5cb3173141db31142f7ad8c03a50be8ef6d59b1a47bf7a39f3a59e85517` |
| h-neg-3 / H.test_h03_failed_closure | `575486235d36dd08259e8a5ced10237c5957fa989a42cdea5e09be952d581bd9` |
| h-neg-2 / H.test_h03_no_adoption_unenrolled | `f10e196b277fe4bd396aadd382ed59fc608d918084eb1ca804cc91cbe67e6b92` |
| h-neg-1 / H.test_h02_wrong_scope_before_io | `8b96ac8ac7b5c38201a166b74bdb7117068aee0da6e4cf970201c3b3a60d85c7` |
| old-30 / C.test_05_stop_before_claim | `316f0533d1f91264d8b6bdbb42c74ba0d9add78891d380d54d8ab330d64c7016` |
| old-29 / C.test_03_no_public_or_ambient_dispatch | `de23549816c234b4d7aaa21323ac9d3726ac17b0413f9eeead94444a4100c0db` |
| old-28 / C.test_02_wrong_scope_model_and_old_type | `684f3d96020d44d01a45efc481830a33d4cb4333b35a5c2487690fcca51930c3` |
| old-27 / L.test_08_invalid_usage | `1815634647461f3c75f1eda1526a01024a3cb7b1058e91977233a0ff2d17b5b4` |
| old-26 / L.test_07_tamper_before_close | `8e257105932ba73c0d6e51273c416cba0d276ede1119c62db946c1c108e52063` |
| old-25 / L.test_06_prompt_proof_mismatch | `da6cea4b9e46a6036ea16567881578001c15fa0b1e41a66e96596babe57ca71e` |
| old-24 / L.test_05_stop_after_first_byte | `b343db2f2b666eeb54e8dadebd271312b71cb22b4a580b7d9de643e97093c93d` |
| old-23 / L.test_04_context_denial | `4091ee43b8924099352ee3b28c0f37cbe62afb978a58635e434775cfb0945a34` |
| old-22 / L.test_03_stale_proof | `d9140071bce950e3096146c9558af50a61871a0a9e07375afd9a2d4912446c7c` |
| old-21 / L.test_02_invalid_model_response | `2da5410d6738a453d29993b7390824319df6c1cb3b01b9b6eec22d7d2d11b1dd` |
| old-20 / L.test_01_actual_selected_local | `e0ffddbafb1b5798994b65d9bcb17e594c2ad8ba6fed060687153443d2e1b792` |
| pump-type / P.test_h02_wrong_scope_before_owner_io | `dc9af733f1ecfa31e5762ba76c49c5b16bd591b58a146e9813a6fb8dbf6a316c` |


Reproduction: materialize the exact Git tree read-only, run each selector in a separate newly provisioned root with the following external synthetic guard/runner. These scripts are evidence for the worker isolation harness, not product modules or new runtime permissions. The guard blocks actual credential/provider module source/import, real socket/process/native calls and unknown SQLite paths; the original fixture supplies its independently bound stub ports for unrelated effects, with the original actual export guard re-bound only to the independent dummy-only known_secrets port for H. This is not OS-level hostile-user containment. The AST-only detached check does not import the product or CLE. No new path beyond this report is added for the harness.

```python
import os,sys,threading,unittest,sqlite3,ctypes,ctypes.wintypes,ast
from pathlib import Path
from urllib.parse import urlsplit,unquote
from importlib import import_module
from types import ModuleType
root=Path(os.environ['TMPDIR']).parent.resolve();src=Path('/tmp/nz580/source').resolve();stdlib=Path(os.__file__).resolve().parent
os.umask(0o077);denials=[];local=threading.local();dbpaths=set()
assert os.geteuid()!=0 and not src.stat().st_mode&0o222 and len(sys.argv)==2
sel=sys.argv[1]
print('UID',os.geteuid(),'PID',os.getpid(),'SELECTOR',sel,flush=True)
def forbidden(*a,**kw):raise AssertionError("unapproved port")
cred=ModuleType('credentials');cred.load=cred.save=cred.forget=cred._dpapi=forbidden
sys.modules['credentials']=cred
def under(p,q):return p==q or q in p.parents
def path(x,fd=None):
    if isinstance(x,int):return Path(os.readlink('/proc/self/fd/'+str(x))).resolve()
    p=Path(os.fsdecode(x))
    if not p.is_absolute() and fd is not None:p=Path(os.readlink('/proc/self/fd/'+str(fd)))/p
    return p.resolve()
def deny(e,x):denials.append((e,str(x)));raise PermissionError('synthetic audit denial '+e)
orig=os.open
def wrap(p,flags,*a,dir_fd=None,**kw):
    before=getattr(local,'fd',None);local.fd=dir_fd
    try:return orig(p,flags,*a,dir_fd=dir_fd,**kw)
    finally:local.fd=before
os.open=wrap
def allowed(p,w=False):return under(p,root) or not w and (under(p,src) or under(p,stdlib))
def ancestor(p):return p in root.parents
blocked={'credentials','model_registry','managed_process','gemini_api','python_lab','data_engine','semantic_memory','groq','openai','google','anthropic','external_providers','learning_core','learning_host','learning_admission_port','learning_authority_port','cle_active_profile','cle_shadow_profile'}
def audit(e,a):
    if e.startswith(('socket.','subprocess.','ctypes.')) or e in ('os.system','os.fork','os.forkpty','os.exec','os.spawn','os.posix_spawn','os.startfile','urllib.Request','webbrowser.open'):deny(e,a[:1])
    if e=='import':
        n=a[0].split('.')[0]
        if n in blocked and n not in sys.modules:deny(e,a[:1])
    if e=='open':
        x,mode,flags=a
        if isinstance(x,int):return
        p=path(x,getattr(local,'fd',None));w=bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
        if p.parent==src and p.stem in blocked:deny(e,p)
        if under(p,src/'learning_core') and sel!='off_ast':deny(e,p)
        if not allowed(p,w) and not (not w and flags&os.O_DIRECTORY and ancestor(p)):deny(e,p)
    if e=='sqlite3.connect':
        x=os.fsdecode(a[0])
        if x.startswith('file:'):x=unquote(urlsplit(x).path)
        p=path(x)
        prefix='nz525-' if sel.startswith('test_selected_pump_historical.') else 'nz508-'
        if p.name!='studio.sqlite' or p.parent.name!='workspace' or p.parent.parent.name!='profile' or not p.parent.parent.parent.name.startswith(prefix) or p.parent.parent.parent.parent!=root/'tmp':deny(e,p)
        dbpaths.add(p)
        if len(dbpaths)>1:deny(e,'excess fixture DB')
    if e in ('os.mkdir','os.remove','os.rmdir','os.chmod','os.utime'):
        fd=a[-1] if type(a[-1]) is int and a[-1]>=0 and e!='os.chmod' else None
        p=path(a[0],fd)
        if e=='os.mkdir' and ancestor(p) and p.is_dir():raise FileExistsError(str(p))
        if not under(p,root):deny(e,a)
    if e in ('os.rename','os.link'):
        p,q=path(a[0],a[2] if len(a)>2 and type(a[2]) is int and a[2]>=0 else None),path(a[1],a[3] if len(a)>3 and type(a[3]) is int and a[3]>=0 else None)
        if not under(p,root) or not under(q,root):deny(e,a)
    if e=='os.symlink' and (not under(path(a[0]),root) or not under(path(a[1]),root)):deny(e,a)
    if e in ('os.listdir','os.scandir') and not allowed(path(a[0] if a[0] is not None else '.')):deny(e,a)
sys.addaudithook(audit);sys.path[:0]=[str(src),str(src/'tests')]
try:
    if sel=='off_ast':
        # Exact original scanner and exact method body, detached AST only.
        tree=ast.parse((src/'tests/test_learning_off_boundary.py').read_text())
        names={'EXPERIMENTAL_CLE_MODULES','DETACHED_HOST_MODULES','INERT_PRODUCT_HOOKS'}
        nodes=[n for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in names or isinstance(n,ast.FunctionDef) and n.name=='_scan_off_import_boundary']
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='LearningOffBoundaryTests')
        method=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='test_OFF_R02_import_boundary')
        ns={'ast':ast,'ROOT':src}
        # Allow source text audit, not module imports.
        blocked.clear()
        exec(compile(ast.Module(body=nodes+[method],type_ignores=[]),'original OFF AST only','exec'),ns)
        case=type('DetachedOriginalAST',(unittest.TestCase,),{'test_OFF_R02_import_boundary':ns[method.name]})
        result=unittest.TextTestRunner(verbosity=2,failfast=True).run(unittest.TestSuite([case(method.name)]))
    else:
        mod,cl,method=sel.split('.');m=import_module(mod);cls=getattr(m,cl)
        result=unittest.TextTestRunner(verbosity=2,failfast=True).run(unittest.TestSuite([cls(method)]))
    code=0 if result.wasSuccessful() and not denials and len(dbpaths)==(0 if sel=='off_ast' else 1) and not any(x=='learning_core' or x.startswith('learning_core.') for x in sys.modules) else 1
finally:
    print('AUDIT_DENIALS',len(denials),'SQLITE_PATHS',len(dbpaths),file=sys.stderr)
    for d in denials:print(d,file=sys.stderr)
sys.exit(code)
```

```bash
#!/bin/bash
set -u
umask 077
label="$1";selector="$2"
r=/tmp/nz580/"$label"
mkdir "$r" || exit 1
mkdir "$r"/{tmp,home} || exit 1
P=$(command -v python)
cd "$r" || exit 1
env -i HOME="$r/home" TMPDIR="$r/tmp" NAZERA_SESSION_POLICY=restricted LC_ALL=C.UTF-8 timeout 90s "$P" -I -S -B /tmp/nz580/guard.py "$selector" >"/tmp/nz580/$label.log" 2>&1
rc=$?; cat "/tmp/nz580/$label.log"; sha256sum "/tmp/nz580/$label.log"; exit "$rc"
```

Final changed-root exact AST helper (no runtime import):

```python
"""Static exact scanner source extraction, no product imports."""
import ast,sys,hashlib
from pathlib import Path
src=Path('/tmp/nz580/source')
tree=ast.parse((src/'tests/test_learning_off_boundary.py').read_text())
names={'EXPERIMENTAL_CLE_MODULES','DETACHED_HOST_MODULES','INERT_PRODUCT_HOOKS'}
nodes=[n for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in names or isinstance(n,ast.FunctionDef) and n.name=='_scan_off_import_boundary']
ns={'ast':ast}
exec(compile(ast.Module(body=nodes,type_ignores=[]),'original OFF AST scanner only','exec'),ns)
for name in ['project_mission_execution.py','project_selected_local_history.py']:
    ns['_scan_off_import_boundary'](name,(src/name).read_text());print('PASS exact OFF scanner',name)
assert not any(x=='learning_core' or x.startswith('learning_core.') for x in sys.modules)
p=src/'security_control.py';raw=p.read_bytes()
print('Original security_control blob',hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest())
print('No product imports or DB opens')
```

Learning OFF; Restricted; Free-only; Decision2 OFF; Capture OFF. Existing operational holds unchanged. No subsequent V or CLE admission under this evidence.
