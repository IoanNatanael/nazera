# NZ454 — I3 separate-mode continuation integration

**GO_SCOPED_SEPARATE_MODE_FOR_INDEPENDENT_REVIEW / RAW_LEGACY_HOLD / NO_LIVE_ACTIVATION.** Learning OFF · Restricted · Free-only · Decision2 OFF.

Exact accepted base `c5830be421c7b6429238ddbbb84de5ba9d4943f2`, tree `3baa8fd9c2b18e92e60080ed04303137d2d8ed5c` (304 blobs), parent `5500321166c236e3e26fc60aa5ddac92102336ed`. Exact C review head `4811aaa61d8306f3d277d6e67cdd0d63ff3a6f40`, tree `8e5e94decf0180fa7e96b8c1d76b79df13e4e96d`. Recomputed actual compare against accepted base and frozen: merge base `f535ecdf9f92dab36965cf6942ca76a710a730e5`, C ahead18/behind3 vs accepted, C ahead18/behind0 vs frozen. Recursive non-truncated exact trees: C 278 blobs, frozen255. 23 additions +3 modifications, no removals. Only overlap security_state.py and autonomous_engine.py. Prior security_control.py blob `f659ed43f8a3d07dff27966860f703106326d029` equals frozen before exact replacement. NZ450 inventory doc `d65d909578fa487d48c9454613305f0ca7332dec` at `818088ba3b0454badf840bd634374941819d5f36`.

24 nonoverlapping exact C donor paths, two reconciled paths, one new independent integration test, this evidence document. 25A/3M, 301/301 other parent blobs unchanged. No Git merge/cherry-pick, no new ledger/anchor/authority/owner/schema, no runtime hook or co-enabled mode. Scanner/demo/I4 not started.

| Path | C donor blob | Candidate treatment |
|---|---|---|
| `adaptive_budget_snapshot.py` | `bc6f8da35327d2870f63d04b42e901e6666a5880` | EXACT |
| `adaptive_resource_budget.py` | `1f4930195b1a7bee13d600557028b6741dae1412` | EXACT |
| `autonomous_engine.py` | `a9b02652861d398d55429a6e7c1021a044a4862b` | RECONCILED `9bef5f716de6abac965ff216acaeb67c1864f96b` |
| `continuation_history_projection.py` | `7ac6e62186a99bf5b690b8f67bdd4ea125b1dc1e` | EXACT |
| `continuation_partial_qualification.py` | `2fe2f9eee015026d2b4eaa445d9ca9a665059e0c` | EXACT |
| `docs/architecture/NZ402-ADAPTIVE-RESOURCE-BUDGET.md` | `03d5cb8d0e235fa5ca16426fc609693216c9a7df` | EXACT |
| `docs/architecture/NZ426-DURABLE-CONTINUATION-IDENTITY.md` | `96542a795ec3c8c3c4ab50525aaa3f11fe268ddf` | EXACT |
| `docs/security/NZ427-CONTINUATION-STATIC-REVIEW.md` | `0b10d15b3f802291cf9d369f50309db5320db1e1` | EXACT |
| `docs/security/NZ437-CONTINUATION-ACCOUNTING-STATIC-REVIEW.md` | `8b612b8b6a8c096e758cb56816de1d0c87c12850` | EXACT |
| `docs/security/NZ439-PARTIAL-QUALIFICATION-STATIC-REVIEW.md` | `ee6442a3a4bfd89b4141d3304cf1a4dbaf335a55` | EXACT |
| `docs/security/NZ443-CONTINUATION-HISTORY-STATIC-REVIEW.md` | `0f9f19d72f078d525b95cad0550d4528102cf2c8` | EXACT |
| `docs/security/NZ445-FINAL-PIN-STATIC-REVIEW.md` | `4f75b7fa6174d0c51518e50c6553a7a211fb6141` | EXACT |
| `security_control.py` | `5ee2bfefe21eaf20343f98638e661d88bd764c0d` | EXACT |
| `security_state.py` | `32b08929be38f001c1476529494da4350d160198` | RECONCILED `804219ffa8df892d130c14f3cc2067632545f1f5` |
| `tests/test_adaptive_budget_snapshot.py` | `c4ff727aa58a4b3f4bbdc3bc534a7e44f5922610` | EXACT |
| `tests/test_adaptive_resource_budget.py` | `c60901d1cf144837a6cda772194d0cced0f75665` | EXACT |
| `tests/test_continuation_history_projection.py` | `4c1b9d9c76d671c011f7959abbb1c2ebc8013e0a` | EXACT |
| `tests/test_continuation_partial_qualification.py` | `629c8393e20a107251740241b313eb61fe62e0c5` | EXACT |
| `tests/test_durable_continuation_identity.py` | `8dd6b2c729a924e84db640e49cdeba6b75425843` | EXACT |
| `tools/decision2_advisory/adapter.py` | `8d77bdb2110bf3dd96fb48234a69b168700bacd1` | EXACT |
| `tools/decision2_advisory/NZ398.md` | `252457c742c002be8ec99910faa782c67a9fdc8c` | EXACT |
| `tools/decision2_advisory/README.md` | `fd39d12626d8b67918fffabf50c45135e89bf40a` | EXACT |
| `tools/decision2_advisory/routing_harness.py` | `14ffd453ff1ec638d318c8c5d6eedb3390be1748` | EXACT |
| `tools/decision2_advisory/test_adapter.py` | `ab4663a44ed87eb90b7db542bd36ba3d94b1328b` | EXACT |
| `tools/decision2_advisory/test_routing_harness.py` | `df0e9bab117c0ffc845df657d97446ea5adf833f` | EXACT |
| `tools/decision2_advisory/test_runtime.py` | `4491e9229f4973d8b6174ddafcc335c54c0af7a5` | EXACT |

Parent conflict inputs security_state.py `8b301a204de10fe54265f380cbfb390ccd92780b`, autonomous_engine.py `a4eac16372753474e8a87f2f6ef938fbebc764ef`. New tests/test_integrated_i3_modes.py `607e5ffde3486d36ce49db09797e18d3cc017c70`. NZ453 execution_authority.py `4c330dde9789448be22be5ea42bfc5e4217ada85` exactly unchanged, research_tools.py `c9c9547b77920ac7e6001852b409f1fac7e72311` exactly unchanged.

## Actual reconciliation — explicit mutually exclusive fixtures

### security_state.py (parent diff coordinates)
Exact C helper insertion before snapshot (-144,6), optional continuation validation before unchanged hash loop (-180,6); bounded fixture construction fence (-282,15); pair validation (-529,6), explicit project enable (-565,7), checked writer setup (-700,6), ordinary commit (-732,6 / -743,6), fixture commit exclusion check (-753,6), clearing private markers in commit/rollback (-793,6 / -800,6). Changes:
- Retain exact v1 hash framing for legacy and RELATED, optional CLE/SHADOW/ACTIVE/revision and original result_binding variants. Apply C exact optional continuation schema and row validation only when continuation_binding is present; no legacy row traversal by C. Flag malformed case variant as unsupported, no generic normalization.
- _continuation_schema rejects when the exact column coexists with any project metadata named relation, an explicitly installed project pin or registered bounded project owner. Project names checked by fixed schema metadata lookup, no content scan. _continuation_fixture_check and _continuation_scope demand scalar v1 old digest, no selected project fixture/metadata relation, no registered project owner, original exact independently observed NZ418 owner/anchor/catalog/checkpoint/journal/mission permit. No alteration to the C exact catalog normalization of only continuation column, C result receipt variants, qualification writer or counter semantics.
- Bounded P owner registration now uses one existing protected read **during explicit fixture construction**, before registration and outside profile lock, rejecting C schema before claiming the owner. Reobserve identity and exact unchanged old anchor under existing registration lock. C transition/commit checks refuse a registered P owner. This extra registration preflight is not STOP admission, not a second anchor or writer, and does not change mode2 metadata traversal or bounds. Both enable paths revalidate in their existing checked transaction; no concurrent co-enabled mode or positive claim. Same-user cooperating fixture only, no physical cross-process security or concurrency/liveness certification.
- _validate_pair rejects C schema before metadata of a selected P fixture; enable_project_metadata rejects before approval consumption/DDL; _fixture_commit refuses C schema before pair publication. Preserve one exact schema2 SnapshotPair, 4MiB/4,812,154 bound and P metadata-versus-ledger component checks. Ordinary checked writer runs C commit guard before snapshot/publication; mode2 writer retains original owner/pair commit path with explicit C exclusion, not a bypass of C guard on enabled C. C contexts cleared on commit/rollback, no reanchor/retry. Raw direct mixed schema SQL in C fixture is rejected at protected commit (rollback, no persisted co-enabled schema/anchor); P authorizer disallows C DDL.
- SecurityControl exact donor changes active only when C column is enabled, same POLICY.identity/CAPABILITIES and ordinary behavior. C 1 call/32768 full reservation, tool zero call/tokens, all-state F05/F06 counter checks, original deadline/caps, conservative revoke/recover/STOP, terminal/partial receipt binding and qualification append-once, final exact current read check. Ordinals3/4 remain denied; projected advisory is not dispatch. Neither P mode2 nor legacy calls C record reconciliation; C's legacy _continuation_rows hook checks schema and returns None. STOP admission remains memory latch without scan; existing worker schema check but no C record traversal in P mode. NZ453 status pin uses same actual P pair read after worker; stale/lost read remains unavailable, no added path selection/authority.

### autonomous_engine.py
C hunks at parent -432,7 (private synthetic advisory fixture), -497,6 (one optional fixture call after deterministic validate), -1235,3 (append exact C inert private continuation operation block). Reversed these three added C hunks from resulting file and obtained exact parent bytes, so all I1 R report and other engine code byte-identical. C donor appended tail exact. Default Decision2 OFF, synthetic advisor cannot change decision result, grant, route, budget, terminal or STOP. _finish_inputs_checked / exact receipt-backed selection and source catalogue/ISA section/terminal recheck are preserved. No new review eligibility.

## Actual isolated executed evidence

Linux Python 3.12.16 / SQLite 3.55.0, installed cloud interpreter. 128 pinned stage inputs (including all 24 exact C paths and two parent overlap inputs; separate frozen and C copies strictly for comparison), 129 staged code/doc/test blobs after approved reconciled changes and new test, source-only imports. env -i, TMPDIR and distinct disposable RSA_DATA under owned temp root, Restricted flag, -I -S -B, 90s timeout, CPU80/85s, AS512MiB, FSIZE32MiB, umask077. 15 expected negative audit controls per Python process. No real credentials/provider/model, network/socket, child process, native APIs or listener. Prior exact synthetic credential absence bootstrap one call only in C/import-required fixtures, no real credential registry. Decision2 test fixture may set inert DECISION2_ENABLED=1 and proves it does not activate runtime; no real Decision2 route. Fixture root/lock and DB contents are synthetic. Initial guard denied exact control.sqlite fixture and later host.sqlite/restored.sqlite in SecurityControl original tests, before SQLite effect; allowed only those known disposable fixture filenames under their test-specific guard, no broad relaxation. Initial new M11 oracle checked entry into _continuation_rows rather than actual record traversal; C unchanged legacy hook calls it just to detect optional schema, returns None. New oracle corrected to require None on every legacy hook and zero _continuation_reconcile calls, not weakening original tests or product. Final C/P tests all run on last source identity. Original SecurityControl 2 setup refusals remain raw errors with exact supplemental positive results separately.

### Final class-qualified Python entries and supplemental runs
Command template: `env -i PATH=/usr/local/bin:/usr/bin:/bin LC_ALL=C.UTF-8 TMPDIR="$PWD/runs" RSA_DATA="$PWD/runs/verified_<group>" NAZERA_SESSION_POLICY=restricted timeout 90s python -I -S -B guard.py <selector>`. Exact installed interpreter; supplemental guard command same with specific two method IDs. 

| Selector | Entered | PASS | FAIL | ERROR | SKIP | Exit | seconds | Transcript SHA256 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| test_integrated_i3_modes.ModeTests + ReportCoexistenceTests | 13 | 13 | 0 | 0 | 0 | 0 | 0.372 | `d6a5edab9f958301f8aed6503dadfe289e31d28cf6093bc1cbdc4050283fef1a` |
| test_adaptive_resource_budget.ProjectionTests | 32 | 32 | 0 | 0 | 0 | 0 | 0.115 | `dd73960eca561c4f9e4d63aff916f670b8180054a8c85b81aa96b28779496fb6` |
| test_adaptive_budget_snapshot.SnapshotTests | 19 | 19 | 0 | 0 | 0 | 0 | 0.266 | `c53fd8a2a6fc2b21272bb3971fa693f66b5abcbc5df6beb3a9989bfe69b6077b` |
| test_durable_continuation_identity.ContinuationTests | 36 | 36 | 0 | 0 | 0 | 0 | 1.451 | `e08c0ab81af209759344b5f4b54642312cd73f33f483c1fccd4dd18fce918b99` |
| test_continuation_partial_qualification.PartialTests | 20 | 20 | 0 | 0 | 0 | 0 | 2.067 | `07bb98a514508cd52596659f2481b89d70e8f2d7faf32016f0a3bf4b3bbc4de0` |
| test_continuation_history_projection.HistoryProjectionTests | 26 | 26 | 0 | 0 | 0 | 0 | 3.393 | `bac4f5b6a2e0840e21398c0fa2daaca89baf0c1238f043df778f25b06c04baae` |
| test_adapter.AdvisoryTests | 8 | 8 | 0 | 0 | 0 | 0 | 0.002 | `02f6c8cf339dd72fd307b276ff0be49adee8db25a55dd95bfa0845b4f3c78f14` |
| test_routing_harness.RoutingTests | 5 | 5 | 0 | 0 | 0 | 0 | 0.045 | `1247bdea59429d41b90fcd789c4f568372d27f9f7092420d18a94e44281a149e` |
| test_runtime.RuntimeTests | 4 | 4 | 0 | 0 | 0 | 0 | 0.057 | `0d3ca79eeff5a38a6e97ec3d240117ea2b789d5bc33a3bf252046b7f56878545` |
| test_project_metadata_integrity.IntegrityTests | 31 | 31 | 0 | 0 | 0 | 0 | 2.268 | `137d52cb80c0c2d7e6a787bad5e110f7b099a762c5657ef4b13486e08fe1b81b` |
| test_project_metadata_bounds.BoundsTests | 23 | 23 | 0 | 0 | 0 | 0 | 4.382 | `e65a0970385742f1bc802bf5642c139b70862e519fcf2d8ee5df4a1cbfbbea3d` |
| test_project_native_transaction_owner.NativeTests | 17 | 0 | 0 | 0 | 17 | 0 | 0.000 | `11452cf28aa129b1039a47d15dc779dc2b851be9d0e39a88b0576b253a15cf61` |
| test_security_state_recovery.RecoveryAnchorTests | 5 | 5 | 0 | 0 | 0 | 0 | 0.086 | `be087be5cbbf480053fbfc68011535598d9e9c4b8d5b66c05fb4d38ccc883e71` |
| test_stop_admission.StopAdmission | 22 | 22 | 0 | 0 | 0 | 0 | 0.634 | `3003b17746116699820e97719a49684f73f4e04dc879d6d3995dbffa7f88d1a2` |
| test_stop_status_freshness.StatusFreshnessTests | 17 | 17 | 0 | 0 | 0 | 0 | 0.518 | `0504f2266aa67486b38e9ed56a25e5d6b055213cec2cc7604977bf912e6d6919` |
| test_stop_status_freshness.ProtectedStatusFixtureTests | 1 | 1 | 0 | 0 | 0 | 0 | 0.111 | `1dfaf8567fb7fb99d0a875d49072bdf7c7d186b7162c24f15fdcb07580d945fa` |
| test_stop_status_freshness.SerializedAdapterTests | 2 | 2 | 0 | 0 | 0 | 0 | 0.022 | `c8442d847e15c6de24dc6cc618983c9e41f6e5bb0b89f99b63e9b4a4901e52ba` |
| test_project_read_only_http.ProjectReadOnlyTests | 20 | 20 | 0 | 0 | 0 | 0 | 1.650 | `025c8d955679c7c2ccff9b8121b10662fb8d626afdfb50fd1f5d0816ae4759f0` |
| test_project_fixture_demo.ProjectFixtureDemoTests | 14 | 14 | 0 | 0 | 0 | 0 | 0.975 | `129cf8d4256aab4ab3ff190996afcd53ff95d4a24365583de1929098c9c83024` |
| test_project_memory_scope.ProjectMemoryTests | 27 | 27 | 0 | 0 | 0 | 0 | 0.997 | `04839476b4b53b2aa5570aeac51868123702af63bdc8a8b71a0033c0a2437eb8` |
| test_security_control raw | 14 | 12 | 0 | 2 | 0 | 1 | 0.047 | `ca24ca6fa8df5851587dbcf104d20e58f04c6a12f292ccfc7127fd866994ca6f` |
| test_nz262_revision.Revision | 18 | 18 | 0 | 0 | 0 | 0 | 5.655 | `21926be4ffeabb6a4f8628af4a207e6a46f72242d77a86ac1a94a74d8075aa6c` |
| test_nz262_revision_extra.RevisionExtra | 4 | 4 | 0 | 0 | 0 | 0 | 1.335 | `2202919dd3d43b049c33866aa5932ef986971b3d066afce6a07240ea3b076ec3` |
| test_research_report_sources.ResearchReportTests | 21 | 21 | 0 | 0 | 0 | 0 | 2.421 | `ef1336465b041b5e9e13167985b917f88a9a7b3243463e1c73325e829648a7d4` |
| test_isa_report_evidence.ISAReportTests | 19 | 19 | 0 | 0 | 0 | 0 | 1.978 | `3d677a22785a8762943336ba37ed5fa9a639b1bb8292e76b8089857f12228d3e` |
| test_nz119_review_coverage | 26 | 26 | 0 | 0 | 0 | 0 | 1.270 | `246e70726552112d406fb4ad825a489b04ca4fed0aca63188df05e4e97dc0ecd` |
| test_artifact_provenance | 28 | 28 | 0 | 0 | 0 | 0 | 2.477 | `c1fc1a193179939e379fc0ed708b41d02b5012b3772ae123c9790e727b08bc9e` |
| test_crossref_metadata_evidence.FramedDisclosureFixture | 17 | 17 | 0 | 0 | 0 | 0 | 0.785 | `77f8df332416013bee3d8d01cab4f306963b5a7272d5ce1bc306bce988cbc33f` |
| test_project_scope_adapter.Tests raw | 26 | 24 | 2 | 0 | 0 | 1 | 4.212 | `8183abc698472964ceca5284be8694a09a7dcdeafd3ad7467414fa7fd4496c02` |
| test_operator_pairing.Pairing complete raw | 40 | 37 | 3 | 0 | 0 | 1 | 0.972 | `5e7da2aad3c23ec68d349226a5beb0f35ff1d2e0efef09de4458be0813232083` |
| test_security_control two original affected methods only¹ | 2 | 2 | 0 | 0 | 0 | 0 | 0.020 | `c1dbd68886b8bd7146a06797d43255f55a34abc36fdd98fe2ca9a0a8c32c7f9c` |
| test_operator_pairing.Pairing original explicit P18 | 18 | 18 | 0 | 0 | 0 | 0 | 0.401 | `e0f2dd3a5666e217fcaec022b6aa31d9e9a6f23361d9822fcbbbf058354ed042` |

¹ test_joined_transaction_rolls_back_grant_and_activity and test_sqlite_backup_retains_uncertain_and_stop_latch. Raw group 12 PASS/2 ERROR due to exact disposable DB name guard refusal; supplemental 2/2 PASS after narrow allowlist, no source changes. Do not claim raw group PASS. 575 class-qualified entries across table, 551 PASS / 5 FAIL / 2 ERROR / 17 SKIP. Dedup two exact supplemental methods + 18 explicit Pairing methods repeated in raw + 22 inherited STOP bodies in Pairing yields 533 unique bodies, 514 had a positive applicable fixture execution, two original adapter race bodies remain FAIL and 17 Windows NOT_RUN; no all-green claim. Do not combine with previous NZ451/452/453 counts or preliminary/diagnostics. 

Separate deterministic Node v24.24.0 --permission, exact test/static source read allowlist, env -i, timeout30s, no actual browser/server: project read-only UI 20/20 PASS exit0 SHA `c32b799a3548a56ae43f07eea3c72b0a9130e576a24a2c0807a856a3a76e23e2`; original pairing VM script PASS exit0 SHA `4414a2f12c6136f13b1324ff1173d5ef96244a764f2a9b052509f87d5c52fbab`; original NZ262 UI VM PASS exit0 SHA `23bfecbf3a590223f1000c4c97e00249ddae983b4e78258bd0bc9a313a8aadc8`.

### New mode oracles (13 actual tests)
M01 independent v1 and RELATED rowid digest exact; M02 actual distinct positive P pair and C admitted director with full 32768 reservation, no qualification; M03 C-style independently observed actual P owner path rejected before SQLite open or reservation; M04 actual P ledger writer refuses C enable before owner/DDL; M05 actual C fixture rejects P enable before approval consumption; M06 C rejects project-mode2 read before metadata; M07 checked mixed project table on C refuses commit before anchor (rollback); M08 actual P fixture authorizer rejects C ALTER with unchanged db/anchor; M09 unanchored mixed schema tamper refused no reanchor; M10 actual P STOP latch no ledger read at request, P worker current status, unchanged metadata pair and no C record traversal, stale anchor status HOLD; M11 actual selected NZ446 metadata and ISA receipts through R final report, C legacy hook returns None and no continuation reconciliation or review promotion; M12 actual bounded P registration on enabled C denied with no registry insertion; M13 already registered empty P mode1 rejects C before open, no approval consumed.

### Raw caveats and comparison
NZ453 exact parent reported raw adapter 24/26 (same duplicate-root/CAS SQLite_BUSY/STORE_ERROR vs CONFLICT), independently checked one winner, legacy unchanged, no open transaction, separate deterministic serialized conflicts 2/2 and original busy oracle positive. Current I3 same exact adapter code and original test blob; same 2 failure IDs/expected-vs-observed on combined source, no new content/state evidence of regression. SerializedAdapterTests 2/2. No timeout change, busy mapping, retry, oracle alteration or raw claim. Prior P donor and I1 comparisons and diagnostic SHA recorded in NZ452/NZ453 public evidence. No duplicate donor baseline rerun during I3, no manufactured post-state assertion after an original raw race aborts. Raw Pairing same H02-01/08/14 403 Token invalid when inherited fixture clears token; prior exact P donor baseline in NZ452 and NZ453 confirms same. Proper STOP22, Pairing P18 separately pass. Recovery original 5/5 remains corrected. Raw liveness/caveats HOLD for independent disposition before further admission/release.

## Integrity / limitations

129 staged product/test/doc Git blobs: 24 exact C donor paths, two reconciled, one new test, 102 unchanged staged parent blobs. The two parent/frozen/C comparison inputs kept separate from runnable source. Individual hash-object checked before and after; no source changes after final tests. Main source+guard manifest pre/post 130/130 identical `bfc67998ea6af111c72ed12e732620feb69ff40f1de2f217b94c9a6c029031d1`; guard SHA256 `9d7b02d2735328ec0a8f57ffdfca4a7a2fad178162a363e6bc9d8a46312dc980`. Narrow supplemental guard-only update (two exact test paths) manifest 130/130 `aad86a7ac15b965b24cf52242e79a9281b0df38507aacd542ab398830a01b3a6`, guard `f173cabe83b9f698232f2732e393124aa6b8d6d9edf77cb642a5bb9324d04aee`. Preliminary incorrect new expectation and denied synthetic guard events accounted separately, no forbidden effects. Windows native tests 17 SKIP/NOT_RUN due Linux. No independent physical time guarantee, actual provider quotas, real project roots, native setup, persistence crash/antirollback, live mode integration or actual ordinal3/4. No I4, CI, merge, runtime activation. `[skip ci]`.
