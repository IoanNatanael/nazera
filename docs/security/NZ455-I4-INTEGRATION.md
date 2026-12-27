# NZ455 — I4 separate-mode scanner integration

**GO_SCOPED_FOR_INDEPENDENT_REVIEW / RAW_LEGACY_HOLD / NO_LIVE_ACTIVATION.** Learning OFF · Restricted · Free-only · Decision2 OFF.

Direct operator-approved cloud relay of registry commit `d327b261a452b7c73c96e2711a0d1713014977b6`, exact `missions/NZ-455.json` blob `da78599fd9bc1dd18fbc9c46f529c37a514d9406`. Registry file fetched by immutable path and blob; exact scope matches this relay. No NEXUS transport ATT/ACK/receipt inferred or fabricated. Preflight compare and exact branch ref returned 404, branch and NZ455/NZ-455 commit searches returned no hits; no other execution identified in visible work history. Rechecked absent before publication. NZ454 closed by artifact verification and static scoped review only; its transport receipt was not observed. Historical I3 raw 575 entries: 551 PASS / 5 FAIL / 2 ERROR / 17 Windows SKIP; deduplicated 533 bodies, 514 scoped positive, two adapter FAIL and 17 native NOT_RUN. Historical three Pairing failures and two guard setup errors with narrow supplements retained; no all-green claim.

## Immutable inputs and delta

Exact accepted I3 parent `5f8c1e638dd157b966499a44ee3947ee42ca586c`, tree `4f3208a59f7510712f47b544f5654478b9db9b5e` (329 blobs), parent `c5830be421c7b6429238ddbbb84de5ba9d4943f2`. Exact scanner donor S `e9539b667e2f3562ebf77f2d531c6e38a09b3535`, tree `c3b54153aac5fd903d067658e08757e8461494d6` (273 blobs), exact common frozen `f535ecdf9f92dab36965cf6942ca76a710a730e5`, tree `8167ab41853c3ac31cb862d36a0739d3e170e635` (255 blobs). NZ450 inventory `818088ba3b0454badf840bd634374941819d5f36`, exact `docs/architecture/NZ450-INTEGRATION-INVENTORY.md` blob `d65d909578fa487d48c9454613305f0ca7332dec`. Actual compare S relative frozen: ahead13/behind0, exact merge base frozen, 18A/3M, no deletions or renames; non-truncated recursive trees corroborate all paths. The two differing overlaps against I3 are security_control.py and execution_authority.py; I3 managed_process.py equals frozen `91fe173efcfe2a1e19f298ea22d23b0573d435a5`. Verified each exact Git blob locally before use. Exact S donor imports: 18 added blobs + managed_process.py. Only two existing code files reconciled. One new test `tests/test_integrated_i4_modes.py` blob `fcb362805b78d2c5fe31a37bcb1d7c4d95258042`, this evidence document. Intended final tree delta 20A/3M from I3, 326 other parent blobs unchanged; Git publication from one parent only, no merge, cherry-pick or force-push. No I5.

| Path | Exact S donor blob | Candidate treatment |
|---|---|---|
| `docs/security/GITLEAKS-8.30.1-ELIGIBILITY-LOCK.md` | `1ad7cfb1927e5219da5ecc1bf998b622685267fd` | EXACT |
| `docs/security/NZ375-PRODUCT-SECURITY-GATE.md` | `37a04e67979f938b8b94251553b795241368fa9a` | EXACT |
| `docs/security/NZ404-GITLEAKS-CONTROLLED-FIXTURE.md` | `7491df0f223f59a981e46bec4cd39740e04057f9` | EXACT |
| `docs/security/NZ409-GITLEAKS-ARTIFACT-PROVENANCE.md` | `735e1b637e3875d5e35e9e3d07e4269a25b9c4ef` | EXACT |
| `docs/security/NZ412-GITLEAKS-EFFECTIVE-RULES-HOST.md` | `51995a8c81fbb870851f151910cf33e2b3a0dec6` | EXACT |
| `docs/security/NZ422-SCANNER-NATIVE-AUTHORITY.md` | `89e40d3cd32987e22ab6513fe0b42b06ed6db952` | EXACT |
| `docs/security/NZ425-GENERIC-BASELINE-PARITY.md` | `34ab687d5b34149a349f24f9b445a8d7a137c8ee` | EXACT |
| `docs/security/NZ444-SCANNER-PROCESS-STATIC-REVIEW.md` | `ccacad3e9aa6d5c4c86adb0fa07f4f0ce2a80018` | EXACT |
| `execution_authority.py` | `36e9ce62dd33352b8627415c83504854dfabfcc9` | RECONCILED `3539e3f34eeb035615590977d6d08909ae3ab253` |
| `managed_process.py` | `25ada24ec38d8ed2f1f723ec1c7cf0f6609d67dc` | EXACT |
| `security_control.py` | `3a7327764b7ab550e2e97520fd19fa79aa824b16` | RECONCILED `22db1802cba7d99488b2b10ce6ebaf5cb0db79ef` |
| `tests/test_gitleaks_controlled_run.py` | `8a2b3f8104c620930b56ae164abdc39d6f1d8345` | EXACT |
| `tests/test_gitleaks_effective_rules.py` | `7448ef2f710e9609930623f07476c4930fd3b8b5` | EXACT |
| `tests/test_gitleaks_evidence_adapter.py` | `93a13c5c3a08d701d44b16a336573e3da3f4221a` | EXACT |
| `tests/test_product_security_gate.py` | `93ace24185eaa38f416c1da9854e8140213ea866` | EXACT |
| `tests/test_scanner_native_authority.py` | `e914750369acc428d228b166bd087430f388e1b7` | EXACT |
| `tests/test_scanner_native_process.py` | `58657b351028b0a6f269ff090c20ec3dbbd526da` | EXACT |
| `tools/gitleaks_controlled_run.py` | `00a012868b43a73c9e2ac11c8bbe9521491b0cd3` | EXACT |
| `tools/gitleaks_effective_rules.py` | `e36c05ebd560d0e05a565085ef16c99371d92af5` | EXACT |
| `tools/gitleaks_evidence_adapter.py` | `5427c19b761b38b179f2e721d7e1171a83b0d706` | EXACT |
| `tools/product_security_gate.py` | `06c746e4600aa1991c5ccdeedd347521626bedbe` | EXACT |

## Actual source reconciliation

**execution_authority.py**: parent `4c330dde9789448be22be5ea42bfc5e4217ada85` -> candidate `3539e3f34eeb035615590977d6d08909ae3ab253`. Parent-relative hunks at -4, -21, -50, -58, -83, -123, -141, -257, -315, -799, -840, -875 and -886 (inserted private S tail). Added S dataclass imports, reserved namespace rejection before existing request/install/grant/scope/recheck/lineage/Crossref/operator-session/operator-leaf/operator-mutation entries, and exact S private scanner tail. All donor-only functions byte-identical by AST source segment comparison. Parent emergency_stop, request_emergency_stop, _latched_status, status, startup_recover and other STOP helpers byte-identical by source segment; do not extend STOP admission with any traversal. The persisted STOP witness is still the actual writer path/pin/session/selector/marker root, with bounded protected read and positive reader exit only on status. Stale/unavailable persistence remains unconfirmed. No changes to common STOP admission/worker flow. Private scanner public gate remains unconditionally HOLD_SCANNER_EGRESS_UNAVAILABLE before DB, slot, proof/callback or provider.

**security_control.py**: parent `5ee2bfefe21eaf20343f98638e661d88bd764c0d` -> candidate `22db1802cba7d99488b2b10ce6ebaf5cb0db79ef`. Parent-relative hunks at -6, -81, -582, -696, -707, -717, -741, -756, -854, -891, -926, -993, -1018, -1037, -1093 and -1185. Combined disjoint exact C and S private declarations. S namespace guards and exact common _insert_grant/_reserve_checked/_finalize_checked preserved; ordinary entry points still use existing _check and transaction. Existing C _continuation_private_required, exact fixed 1/32768 model reservation and 0/0 tool reservation, binding validation, _continuation_partial_record/_continuation_record, bind_continuation_reserved/_continuation_seal/append-only qualification, and C private writer checks remain without schema or policy change.
- _check retains C private scope and reservation checks and S namespace rejection. Moved original C expiry conservative sealing immediately after the identical expiration UPDATE in common S _check_budget. No new budget algorithm; S scanner calls same helper only after exact scanner catalog check; classic schema returns false from the C schema probe without C row traversal. Existing C all-state reconciliation and reservation accounting remain in exact unchanged autonomous_engine.py/security_state.py. Revocation of unused C bound lease retains its original admission, conservative terminal and full historical liability, not a refunded model permit.
- _dispatch_checked incorporates the exact C _continuation_dispatch_check before existing CLE check and started UPDATE. Generic dispatch still refuses S namespace and repeats _check; S private scanner dispatch first validates exact joined fixture/plan/lease. No duplicate reserve, dispatch, CLE, activity or grant. _check_running_checked remains S common helper; public check_running retains C generic denial and row-level S namespace check. Generic finalize retains C private writer requirement and S row-based namespace denial before exact checked helper. Effect/transport/quota/Crossref and ordinary grants retain C protections and S reserved namespace rejection.
- Exact C conservative terminal calls in cancel, interrupt_mission, revoke_mission, emergency_stop and recover preserved; none removed or weakened. C newly terminal revoked/uncertain rows retain immutable bound record, no invented result/event/cleanup/observed usage. Existing private terminal/qualification writers and ordinal3/4 refusal unchanged. _SCHEMA, POLICY.identity, CAPABILITIES, MODEL_CALLS, EXTERNAL unchanged.
- _scanner_joined: existing exact S path/plan/checked transaction/catalog preserved, added explicit scalar string _before, no project _fixture and existing _require_policy_owner(path,None) to reject registered project owner; never replaces catalog with generic allowlist. _scanner_catalog exact donor (classic missions + common authority and optional complete CLE envelope only). A C-enabled column changes exact executions DDL and/or C catalog; P mode2 paired anchor/registered owner is refused by existing host access boundary, and any project table would also fail scanner exact catalog. No scanner insertion, DDL, reserve or grant on wrong modes. Positive S, P and C are separate disposable hosts, not co-enabled. Explicit P owner registration on an existing S-shaped unadmitted classic fixture is refused by S before sqlite open. A conflicting independently created owner or restore after admission can deny subsequent access; no liveness or physical ownership claim.
- Only S-only helpers with changed AST source segments: _check_budget (C seal), _dispatch_checked (C dispatch binding), _scanner_joined (explicit owner/anchor type). S managed_process.py exact bytes; its separate 8-process/512MiB profile, 90s absolute deadline and 15s cleanup, inert fixed catalog, private port, assignment/register/recheck then one release, root exit and active=0, both EOF/readers and close, uncertain ambiguous cleanup, no existing WindowsJob default changes. No actual OS process or scanner started.

`security_state.py` `804219ffa8df892d130c14f3cc2067632545f1f5`, `autonomous_engine.py` `9bef5f716de6abac965ff216acaeb67c1864f96b`, `research_tools.py` `c9c9547b77920ac7e6001852b409f1fac7e72311` exact I3 unchanged, as are bounded P schema2/anchor, old v1/RELATED digest, C checkpoint/receipt/qualification/final pin, I1 R metadata+ISA report and Decision2 OFF. No extra entry, schema, anchor, authority, grant, runtime hook or policy.

## New actual intersections (10 distinct, 10/10 in preliminary and all three subsequent campaigns)

I401 public HOLD before DB, generic reserve namespace pre-DB and generic finalize of actual S row denied unchanged; I402 independently pinned scanner-shaped copy of actual enabled C store with 1 call/32768 reserved, anchored read confirms C and exact S catalog rejection before grant/reserve/anchor publication; I403 anchored exact P pair copied into valid S path, refusal before grant/reserve/publication and both originals/copies unchanged; I404 actual registered bounded P mode1 owner with real fixture locks on S-shaped classic DB denied before SQLite open; I405 actual C bound undispatched lease expires via common checked budget helper, conservative terminal appended, full reservation retained; I406 revoke/I407 STOP/I408 recover analogous actual C bound reserved transitions, immutable admission, null unknown metrics/cleanup, no qualification and no subsequent replay; I409 S actual CLE/slot/grant single charge, zero calls/tokens, uncertainty no retry/second approval; I410 actual P protected pair, C admitted director full reservation, S terminal synthetic success, separate ordinary grant/dispatch/finalize unchanged. Wrong-mode probes use exact path/identity/manifest and typed approvals; copied stores are only disposable probes, not a new owner or positive runtime path.

## Actual guarded offline execution

Linux CPython 3.12.16 / SQLite 3.55.0; Node v24.24.0 synthetic VM only. 167 staged product/test/doc Git blobs (148 pinned accepted I3 stage inputs, 18 donor additions and one new test; three replacements among prior inputs); prior 148 baseline blobs matched exact I3 tree. All 19 exact donor paths read and hash-object verified; both original overlap inputs verified. No stage source modified after final tests; only this evidence doc subsequently added. Official Gitleaks v8.30.1 public `config/gitleaks.toml`, Git blob `256f64790ea6d954f0041024be2938089ae1e7a7`, 97,731 bytes, SHA256 `e163e53b9e7e8a8511e77271e2b323ed057759542a6d988258afe3a1fa329caf`, fetched and pinned during preparation only; parser tests do not execute regexes, binary, scan, git commands, real scanner or effective rule proof.

Each Python group ran with env -i, isolated owned disposable TMPDIR/HOME/RSA_DATA, exact installed interpreter -I -S -B, 90s timeout, CPU80/85s, AS512MiB, FSIZE32MiB, umask077. 15/15 synthetic negative audit controls per entered group; deny sockets/DNS/connect, subprocess, fork/exec, native DLL/extension loading, external leaf reads, foreign writes, credentials, unlisted SQLite filenames or paths. Exact stage and stdlib readonly; only pinned tagged TOML/harness read. Temporary artifacts/DB confined to each group's root; no active PC/profile/data, provider/API, real credentials, process/native adapter, app listener/start or CI. Python audit guard is a cooperating test boundary not physical OS isolation.

Initial raw guard refused safe_artifacts POSIX directory traversal because audit open lacks dir_fd, and refused one exact disposable control.sqlite in adaptive budget fixture. Raw errors retained below. Supplement 1 resolved actual dir_fd for os.open but still denied create-at of existing ancestor directories. Final guard permits only read-only O_DIRECTORY|O_NOFOLLOW handles for exact existing run ancestors (no enumeration or external leaf access); when safe_artifacts attempts mkdir-at on an independently observed existing exact ancestor, raises EEXIST before any mutation, matching existing-directory outcome. Other external mutations remain denied. Added exact control.sqlite only for adaptive budget group; SecurityControl known historical disposable control/host/restored/missing filenames explicitly allowed for that group, not global. All guard corrections external to product/test stage, no original oracle or product change. Complete final campaign reran every original group and additional H08/H07 with corrected guard, zero unexpected guard denials. Initial preliminary runner PATH miss and harness json import NameError occurred before bodies; then 10/10 preliminary I4. No source result presented from those setup errors.

Command template (selectors named below): `env -i PATH=... LC_ALL=C.UTF-8 HOME="$RUN" TMPDIR="$RUN" RSA_DATA="$RUN/profile" NAZERA_SESSION_POLICY=restricted DB_NAMES="<exact group basename allowlist>" NZ414_TAGGED_TOML="$PIN" NZ425_TAGGED_TOML="$PIN" timeout 90s <pinned-python> -I -S -B guard.py <selectors>`. Executed local code only in disposable POSIX staging; GitHub reads before, writes after tests, not during test processes. Node VM separately `node --permission --allow-fs-read=<exact test> --allow-fs-read=<static/ui.js> --allow-fs-read=<static/index.html> <test>`, env -i, timeout30s, no child/native browser/HTTP.

### Complete final campaign: 733 entries, 708 PASS / 6 FAIL / 1 ERROR / 18 SKIP

| Group | Entered | PASS | FAIL | ERROR | SKIP | Guard denials | Exit | seconds | Transcript SHA256 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| qualified_i4 | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0.634 | `f18b461cb9e64495f7235dc1843c99460cfb97fb5ef5ac377967c9e23c097e48` |
| qualified_gate | 34 | 34 | 0 | 0 | 0 | 0 | 0 | 0.099 | `2083fb25eb618e49056677b3d2aa225b70cdd65a89c260974adc418d6cf7f589` |
| qualified_evidence | 31 | 31 | 0 | 0 | 0 | 0 | 0 | 0.159 | `3115001a5232837e3baa44d27e6c6873f551db7ec0191585886791f94d53d26d` |
| qualified_controlled | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0.127 | `4b283bebc5c58044b6f21e754b47dd074555b26c307dd6508bf05a42a37146c3` |
| qualified_rules | 25 | 25 | 0 | 0 | 0 | 0 | 0 | 0.383 | `61e229dbbf779a93e21a0109d2bea450171cff0e6af710a0e409b3b052e9986c` |
| qualified_scannerA | 19 | 19 | 0 | 0 | 0 | 0 | 0 | 0.846 | `4843c8bf9f99bf530ad48765a6bd21d0f843dfab1a2aec866e2524ec3ab7ce6a` |
| qualified_scannerB | 31 | 31 | 0 | 0 | 0 | 0 | 0 | 1.551 | `8751136ce28615ab6856ed09085b2c102650a315d117faa0522e42cef8443f60` |
| qualified_security | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 0.151 | `ecd37f6ef8ae3433e018ba400829b128c2ca9593b89f5901683cc6110c64580f` |
| qualified_dispatch | 17 | 15 | 1 | 1 | 0 | 0 | 1 | 0.615 | `6bd2bea5e306f0525ebc6fb97f167de51e2bbba3dbc9f57de8df4de927d328f9` |
| qualified_stop | 22 | 22 | 0 | 0 | 0 | 0 | 0 | 1.111 | `04e1618e39910c37e1c4952441e669c103fe7a8bca4bae3a2f8bad79c446df6f` |
| qualified_managed | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0.070 | `9a6c36079d08d0d8247e6eca116c72549e1dd79763f028b1c4d64bd299cdd1ed` |
| qualified_cle | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0.166 | `1cc285f0dce58f363922d7a75b9cf0d8a1586cf7fa78c3ebb465260e037bd640` |
| qualified_ca | 32 | 32 | 0 | 0 | 0 | 0 | 0 | 0.289 | `ba496aba98f6b5d3970de451f4195fffb30f21b796577769ec0c0f457f9c6512` |
| qualified_cb | 19 | 19 | 0 | 0 | 0 | 0 | 0 | 0.451 | `368f677afdf08b7fe720e8bc384f811d908e1516bcea304af49057b2e8f6efdb` |
| qualified_cc | 36 | 36 | 0 | 0 | 0 | 0 | 0 | 1.742 | `acb493b3bb4b1bd61d8c3b10fd7fc5f5e9a0e2fb9b6da12109440e2af184cd67` |
| qualified_cq | 20 | 20 | 0 | 0 | 0 | 0 | 0 | 2.687 | `1c9e8e4c89d66e1dbd28659044632291808485069392392e2fa67ab9c1f29e72` |
| qualified_ch | 26 | 26 | 0 | 0 | 0 | 0 | 0 | 4.909 | `467ec3a8547937015987d407baa5a1160a4762c8fa18add25daa029e2f323b42` |
| qualified_i3 | 13 | 13 | 0 | 0 | 0 | 0 | 0 | 0.834 | `ea4f033e3e1b31c19ed6bf5e491e5af62add16a504907d092888ebbe9d524434` |
| qualified_integrity | 31 | 31 | 0 | 0 | 0 | 0 | 0 | 2.938 | `5ca51fb10c454b7baf12dc8dc0bb3c1a2d5799d50cb4a2d98e3fe061d56e1532` |
| qualified_bounds | 23 | 23 | 0 | 0 | 0 | 0 | 0 | 4.195 | `6156ec836d659f4b0a04b8475c6e5f270318f6155650fd884a99bf86b12b793d` |
| qualified_nativeP | 17 | 0 | 0 | 0 | 17 | 0 | 0 | 0.137 | `71f215fbb56575b4efeac1bb895a564eb45180df676c0ce4301a912c31535993` |
| qualified_recovery | 5 | 5 | 0 | 0 | 0 | 0 | 0 | 0.326 | `e6c6358a4d5bcdf0b02b78c38e5d90c0dc84c95de6367573b4cc16b6ac42467a` |
| qualified_freshness | 20 | 20 | 0 | 0 | 0 | 0 | 0 | 1.002 | `a666480484f20d8339c790e5536b0ded4a2a8252684f90e9b37d6116693fc014` |
| qualified_http | 20 | 20 | 0 | 0 | 0 | 0 | 0 | 2.173 | `6a77733f2a0419cf1ee6ca478bc59adfe71b583a913b6cab2ee3e7e8c821db8e` |
| qualified_demo | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 1.301 | `bdc2cf4eab606d34ec0cf4c921ffe4b401458b8e6a2aa8faa8744e9c872b748a` |
| qualified_memory | 27 | 27 | 0 | 0 | 0 | 0 | 0 | 1.338 | `a21951549ff188d96ba80eff044e8ba758043c9ca7a408d6cd2283a75f6e6449` |
| qualified_adapter | 26 | 24 | 2 | 0 | 0 | 0 | 1 | 4.320 | `7c6c1a32008f060bc34ca42b4dbfc17e5e8e413c8fce940d5564d7b3efc8a722` |
| qualified_pairing | 40 | 37 | 3 | 0 | 0 | 0 | 1 | 1.496 | `c04d32bdd1e79a9321649e6c3f9cf620da2c4fcaaef9833ac45f358deeb3990a` |
| qualified_revision | 22 | 22 | 0 | 0 | 0 | 0 | 0 | 10.297 | `1571110dcbf21d511f689fca26200f9032c6e3945e103a55e793bf0cf932bfbd` |
| qualified_research | 21 | 21 | 0 | 0 | 0 | 0 | 0 | 3.290 | `c431bbe38d2f0e846cb4d24e6edac58fa58776652a4013dbc6ad1d33b1bc5c7d` |
| qualified_isa | 19 | 19 | 0 | 0 | 0 | 0 | 0 | 3.283 | `9b391bf97c9bd9d72599e974e8ef9c5759f591fabd3a3ddcc2720e68f7e731d0` |
| qualified_crossref | 17 | 17 | 0 | 0 | 0 | 0 | 0 | 0.920 | `24205e62202b2fd41fe46a9df5f12af299745d1ffa309aa2ef39a56ca73fc7aa` |
| qualified_advisory | 17 | 17 | 0 | 0 | 0 | 0 | 0 | 0.212 | `36892b318b77bff3ee1b57576bc6f7bfe9efd6a35154f3663f68a630199b3a54` |
| qualified_h08 | 26 | 26 | 0 | 0 | 0 | 0 | 0 | 1.959 | `fddb7742fe247797992e05d096329375c5a80a42d2c78a214cf6d19a90ce2bb3` |
| qualified_h07 | 28 | 28 | 0 | 0 | 0 | 0 | 0 | 3.435 | `4bfc40dd689ebc6c6b4a9f4018db32eafc2b3cd4c0aa5e3c8cfb326cbf5498a6` |

Complete final dedup: 711 distinct method bodies after mapping 22 inherited Pairing H02 methods to their actual StopAdmission bodies; 689 with at least one scoped positive, four without a positive in this complete run, 18 Windows NOT_RUN (one JobTests native, 17 P owner native). Separate single dispatch STOP positive gives 690 with at least one scoped positive across campaigns, not a raw pass; 3 no positive remain. Additional P18 separately 18/18. Do not sum across prior NZ454, reruns, supplements, donor/test baseline or Node.

### Selectors and exact disposable SQLite filename groups

- i4=test_integrated_i4_modes.IntersectionTests; gate=test_product_security_gate.Tests; evidence=test_gitleaks_evidence_adapter.EvidenceTests; controlled=test_gitleaks_controlled_run.ControlledFixture; rules=test_gitleaks_effective_rules; scannerA=test_scanner_native_authority.ScannerTests (all A01–A10 bodies 19); scannerB=test_scanner_native_process.ScannerProcessTests (B01–B31); stop=test_stop_admission.StopAdmission; managed=test_managed_process.JobTests; each studio.sqlite only.
- security=test_security_control.SecurityControlTests (control.sqlite, host.sqlite, restored.sqlite, missing.sqlite); dispatch=test_execution_dispatch.DispatchTests (studio.sqlite, quota.sqlite, providers.sqlite, memory.sqlite, benchmarks.sqlite); cle=test_cle_admission_registry_local.TypedRegistryTests (studio.sqlite, host.sqlite, shadow.sqlite).
- ca=test_adaptive_resource_budget.ProjectionTests (studio.sqlite, control.sqlite; raw initially studio only); cb=test_adaptive_budget_snapshot.SnapshotTests; cc=test_durable_continuation_identity.ContinuationTests; cq=test_continuation_partial_qualification.PartialTests; ch=test_continuation_history_projection.HistoryProjectionTests (all cb/cc/cq/ch studio.sqlite only).
- i3=test_integrated_i3_modes.ModeTests + ReportCoexistenceTests (studio.sqlite, quota.sqlite, providers.sqlite); integrity=test_project_metadata_integrity.IntegrityTests (same); bounds=test_project_metadata_bounds.BoundsTests; nativeP=test_project_native_transaction_owner.NativeTests (studio only); recovery=test_security_state_recovery.RecoveryAnchorTests; freshness=test_stop_status_freshness.StatusFreshnessTests + ProtectedStatusFixtureTests + SerializedAdapterTests (studio.sqlite, old.sqlite for recovery/freshness); http=test_project_read_only_http.ProjectReadOnlyTests, demo=test_project_fixture_demo.ProjectFixtureDemoTests, adapter=test_project_scope_adapter.Tests, pairing=test_operator_pairing.Pairing (studio only); memory=test_project_memory_scope.ProjectMemoryTests (studio.sqlite, memory.sqlite).
- revision=test_nz262_revision.Revision + test_nz262_revision_extra.RevisionExtra (studio.sqlite, quota.sqlite, providers.sqlite, memory.sqlite, benchmarks.sqlite); research=test_research_report_sources.ResearchReportTests, isa=test_isa_report_evidence.ISAReportTests, crossref=test_crossref_metadata_evidence.FramedDisclosureFixture, h08=test_nz119_review_coverage, h07=test_artifact_provenance (studio.sqlite, quota.sqlite, providers.sqlite); advisory=test_adapter.AdvisoryTests + test_routing_harness.RoutingTests + test_runtime.RuntimeTests (studio.sqlite only).

### Current unresolved raw results and actual exact accepted parent comparison

1. Adapter original 24 PASS/2 FAIL in both I3 and I4 with identical exact test and adapter code: `test_competing_metadata_cas_and_legacy_bytes_same`, `test_competing_metadata_duplicate_root_one_winner`; actual [OK, STORE_ERROR] versus expected [CONFLICT, OK]. Prior NZ453/454 diagnostic established SQLITE_BUSY during BEGIN IMMEDIATE, one committed, unchanged legacy, no open transaction; this rerun observed same outcomes, not fresh verified post-state after failing original assertion. SerializedAdapterTests separately passed 2/2; no automatic retry, timeout change, generic busy-to-conflict map, adapter/product/test mutation. Liveness remains HOLD.
2. Pairing raw 37/40 in both accepted I3 and I4, same H02-01/08/14 403 Token invalid (Pairing.setUp explicitly clears original STOP token). Original separate StopAdmission22/22 and Pairing's explicit own P18 18/18. No weakened auth or raw green. I3 historical two exact guard setup ERROR and narrow supplemental 2/2 preserved; I4 SecurityControl original 14/14 with exact known disposable names.
3. ExecutionDispatch complete suite 15 PASS/1 FAIL/1 ERROR in both I3 (actual current baseline) and I4, no guard denial in corrected runs. ERROR `test_adapter_rejects_modified_arguments_and_replay` at safe_artifacts.bind_result_execution: exact "Result capture identity denied"; original test invokes at.execute directly without required capture_result context; no added bypass. FAIL `test_stop_marker_blocks_effect_before_watchdog_or_database_update` final ledger stopped assertion False in full suite in both; original separately 1/1 PASS on both exact source stages; class-context dependency remains unresolved (isolated_storage only resets _STOP and session paths, not all STOP flight globals). No claim full dispatch green or physical STOP. This is newly recorded comparative inherited result, not a found I4 regression or closed fault. No test correction beyond external guard. Actual original RecoveryAnchor5/5, STOP22/22, status freshness20/20 and I3 mode13/13 on candidate.

### Initial raw campaign (guard setup errors retained) and supplemental/baseline campaigns

First raw campaign 679 entries, 547 PASS / 14 FAIL / 100 ERROR / 18 SKIP. Supplemental/baseline counts separate; corrected complete final table above is not a relabel of raw outcomes. Table includes all entered groups; raw per-test bodies checked by structured runner records. Initial errors from the guard are not counted as successful actual tests merely because no effects occurred.

| Group | Entered | PASS | FAIL | ERROR | SKIP | Guard denials | Exit | seconds | Transcript SHA256 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| i4 | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0.679 | `361953ac04c4c5da1ab23c46469e175fb3176b5a8739aab5752f7ad0b61d7ae5` |
| gate | 34 | 34 | 0 | 0 | 0 | 0 | 0 | 0.092 | `05a26213388173eef6c11258db21ed49c9307262dc11ba1ad22a701eb415008b` |
| evidence | 31 | 31 | 0 | 0 | 0 | 0 | 0 | 0.165 | `6d0db40dcaf7eaadbb06429ef37badca4c3bf950c75ec085fd9bdfef4a61e417` |
| controlled | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0.167 | `e2118baacb4afad31ca357b23f2f41d8981974f2ba38a4df69530f46567b2410` |
| rules | 25 | 25 | 0 | 0 | 0 | 0 | 0 | 0.401 | `60227bec7e76d6244a02bd7956df182797401d6223ee47484e04cd1d3db4db48` |
| scannerA | 19 | 19 | 0 | 0 | 0 | 0 | 0 | 0.814 | `b2c118c85799ee7476489edc9a37896cb95a8b73f9bb89df90dca826534961f4` |
| scannerB | 31 | 31 | 0 | 0 | 0 | 0 | 0 | 1.548 | `a35a7b788e57d9c09816948e85890e30da76af769f771095d7c702862f7bf07d` |
| security | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 0.135 | `e1f3b2e26a4f9851b8c0e90d27eabe901f618915c29c6439e072814ddd6c8568` |
| dispatch | 17 | 8 | 0 | 9 | 0 | 27 | 1 | 0.432 | `587d154ecc034da63c7f1f912d4d3c2657879daa4070cccdfc71af5e69ffb743` |
| stop | 22 | 22 | 0 | 0 | 0 | 0 | 0 | 0.974 | `fa177434082c36344467941a5ded6ac8ab601b274580f348aab62e2e26dc87c9` |
| managed | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0.053 | `f67b4f202989ed82c2de564dc9787751587133c4971d2cfbc14124f06c7fd41a` |
| cle | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0.165 | `570f9e5ac78c18bc64b7f879ffae634fbba2033e8c5cf88423ee392ec7fba2d1` |
| ca | 32 | 31 | 0 | 1 | 0 | 3 | 1 | 0.231 | `dd2abe49099b086f0c41fbf9a7b06cd33216554dbd1144ac573ffd19de77ede6` |
| cb | 19 | 19 | 0 | 0 | 0 | 0 | 0 | 0.386 | `4f1c1e5073deba26a5c4028a42869326cf2fbcd6a2223e064b8c506b7bcaaae2` |
| cc | 36 | 36 | 0 | 0 | 0 | 0 | 0 | 1.765 | `7405a8a8638e0245bd7fc1e2cbf21ad67bf7ac00086e22793fbb1e16e48db173` |
| cq | 20 | 9 | 8 | 3 | 0 | 29 | 1 | 1.950 | `c3e0873176f8ad84d3f13ab8d1609246efe59d5b86ce4e8e3f45d830ce670c47` |
| ch | 26 | 1 | 1 | 24 | 0 | 25 | 1 | 1.908 | `d3c7938a1aafc037f3a4f1bb68e65ae50503cff914dd62e79bfbf007974de4fa` |
| i3 | 13 | 12 | 0 | 1 | 0 | 3 | 1 | 0.515 | `c1fa68d61bbd5dd2644fd02a7551a95e6403e3fc27d216092286f2d7bf611baf` |
| integrity | 31 | 31 | 0 | 0 | 0 | 0 | 0 | 2.270 | `3ea77d2b2279b9f1b0777076c2c519e620a186a865765f43d0568ac22a8306fb` |
| bounds | 23 | 23 | 0 | 0 | 0 | 0 | 0 | 3.949 | `f9bcf7905ae70faeecc1b7bbfb7ed070dc86d31eb851da37705d86db11ff9802` |
| nativeP | 17 | 0 | 0 | 0 | 17 | 0 | 0 | 0.135 | `555ad09ef40548e83bcc1c91602a54d1d44899eab2ef6b4563248356832cda7f` |
| recovery | 5 | 5 | 0 | 0 | 0 | 0 | 0 | 0.295 | `18323224a655ff5e8aed7e2a17cb2b36957818474f0be63d4d9e70e23c6baa01` |
| freshness | 20 | 20 | 0 | 0 | 0 | 0 | 0 | 0.828 | `3cfd9272706adaac4f8f78d26ad31182cdb3fd67dfaff723105060c13f0d0469` |
| http | 20 | 20 | 0 | 0 | 0 | 0 | 0 | 2.201 | `5dc0e8a13fd7c925d01f142708d98af6779f921f3ca55495a98d30dde5c8279d` |
| demo | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 1.462 | `a413f485c761ea6fa28525484f7c741206b75a2ccfb24ebd41cf372a73391991` |
| memory | 27 | 27 | 0 | 0 | 0 | 0 | 0 | 1.353 | `caffe3d1ba379f7dbb4734e02db447a588ad6e3ef3a82fbef8f144a4605d6984` |
| adapter | 26 | 24 | 2 | 0 | 0 | 0 | 1 | 4.329 | `648786dd5022720a936c20ca85172f7fd285dacc1daedaa3a19a96fea82c2b60` |
| pairing | 40 | 37 | 3 | 0 | 0 | 0 | 1 | 1.592 | `b0e22242c111a635de2f7117257d4af4c21e744ecd9183c0199a4d0fb71b6b57` |
| revision | 22 | 0 | 0 | 22 | 0 | 66 | 1 | 0.738 | `ec6c9e5f3e8a1c4b05e6347ef0774c027f902c41102043f9e59a7e2a338e8809` |
| research | 21 | 0 | 0 | 21 | 0 | 63 | 1 | 1.180 | `0d4426c04f75236a395d61faca5446ef8ff393f99819ba3e1cdd03f7b3debbea` |
| isa | 19 | 0 | 0 | 19 | 0 | 57 | 1 | 1.080 | `21d844c4d855d5b34c0ce05492665409759b2639e0a476df909f77ce5ff772e6` |
| crossref | 17 | 17 | 0 | 0 | 0 | 0 | 0 | 1.269 | `6c491a46056379d99b8937ef3451a9517a66f8c175c23562b5de70e09c17794d` |
| advisory | 17 | 17 | 0 | 0 | 0 | 0 | 0 | 0.231 | `6345a7f0884c779d50d84d2b7c978d5cb6c098b2985828458988e9fe10b9825e` |
| dispatch_supp | 17 | 8 | 0 | 9 | 0 | 9 | 1 | 0.427 | `973de686c2ceafba907e17dc8a41ff3e4365127c7b885c49a53d27d8e4787047` |
| dispatch_final | 17 | 15 | 1 | 1 | 0 | 0 | 1 | 0.612 | `d43bd0854ca801e0b04112e7929200169db82bd39a43cfbb964b76ef70eadd4f` |
| ca_final | 32 | 32 | 0 | 0 | 0 | 0 | 0 | 0.257 | `8536cab985862ffb414e92262443375027a9baa0c47f48edcfe517ecd9d942da` |
| cq_final | 20 | 20 | 0 | 0 | 0 | 0 | 0 | 2.749 | `7a41bf47e263a6806ce809b2320e9897363ad51465e875026075191c6ec86fe2` |
| ch_final | 26 | 26 | 0 | 0 | 0 | 0 | 0 | 4.216 | `b5b5b8a572dfc3ac04e393957ab2ae46c4ff55f9ffb7dc63725b1689bbe59ff7` |
| i3_final | 13 | 13 | 0 | 0 | 0 | 0 | 0 | 0.660 | `67d3847168eba8400f0c064efcadf687a3b70f2fef049aced68fb8d508d26ad2` |
| revision_final | 22 | 22 | 0 | 0 | 0 | 0 | 0 | 10.776 | `37a0910dbfcb21d39f32c265c4f74c7801929d448eb54e01641fa1c57f394022` |
| research_final | 21 | 21 | 0 | 0 | 0 | 0 | 0 | 3.244 | `09e1893246ea21ed2d0b6835d83098dabb8ef2222cd52837b5f1eda88288b141` |
| isa_final | 19 | 19 | 0 | 0 | 0 | 0 | 0 | 3.271 | `e1cfd51a21cf2a22d9147c33d562615d629c1bbc3bdb6bfb9f747fa85c699e4f` |
| h08 | 26 | 26 | 0 | 0 | 0 | 0 | 0 | 1.877 | `20a8064b65cc6edfb2130d9f068f9d5815bab1f9b893bbc0242e9c0a467094cf` |
| h07 | 28 | 28 | 0 | 0 | 0 | 0 | 0 | 3.630 | `e768b59a81011489d137beb527da2fa48aa3c2150f7ca81d27c94b0def72f921` |
| pairing18 | 18 | 18 | 0 | 0 | 0 | 0 | 0 | 0.669 | `927ca05a0b7a8e8c1c95f6708892b7fc1c46d7818881fb38cf34743e496c38fb` |
| i4_final | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0.581 | `10629f498248abc9a57bf9bd1586d94dd77cb53dda926f5107a1e6fe7602e791` |
| scannerA_final | 19 | 19 | 0 | 0 | 0 | 0 | 0 | 0.785 | `60f16ee1a407e6875230f008c8cb7952f46a507f87636faf3a4cb96d071a748b` |
| scannerB_final | 31 | 31 | 0 | 0 | 0 | 0 | 0 | 1.559 | `313742aab1ea89ae3d062d3cdaa7041bf0e1c600396e7d00a22a3a9bde0c5bdb` |
| security_final | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 0.115 | `d6006629b50105ce1b747c0faadc792aa292c5d0e971ac66e36ca40c6bb0d324` |
| stop_final | 22 | 22 | 0 | 0 | 0 | 0 | 0 | 0.906 | `e94d804b0ec5584205c192fddee827da26717ac7c2f07a4fd33d68b4b6dab3a9` |
| stop_dispatch_candidate | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0.303 | `01e3464a45e3a5a5b6df875444a7013564bec361c3fd41bdfa8919b62881011f` |
| dispatch_base | 17 | 15 | 1 | 1 | 0 | 0 | 1 | 0.662 | `6dd20e45d25f8bb08cd60646953130bfb7b0b67a67b784cc86c680df463199ad` |
| stop_dispatch_base | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0.267 | `f4f3113313bb1ed1a614e4e42620b908d1a622c7837d7a04538b9c315940743c` |
| adapter_base | 26 | 24 | 2 | 0 | 0 | 0 | 1 | 4.298 | `d968d76ce8d43ddef9fb2e89195b832076c4a2fe8cc9ea1b173a933f38e76061` |
| pairing_base | 40 | 37 | 3 | 0 | 0 | 0 | 1 | 1.329 | `2c087df342b37e178318a3071e429c6e34738a8672bb21a389377ccd91507672` |
| prelim3 | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0.693 | `8e99c0d24b28d869e62bd38949b7e2c093f35ac1e19fbd262b6eafe6f61838a8` |

Supplement table includes 356 entries (345 PASS, 1 FAIL, 10 ERROR; first dispatch_supp guard failure retained), baseline 84 entries (77 PASS, 6 FAIL, 1 ERROR), preliminary 10/10 separate. Baseline stages are 148 exact I3 Git blobs, not C or S donor substituted. Baseline runner same corrected guard logic with baseline stage path. No baseline user data.

Node actual: project readonly VM 20/20 PASS SHA256 `dc82afd7c900b11acc54b1da6ef0af696711c4abf566ea425d578463dd46eb27`; original pairing VM PASS SHA256 `58650c21e442edf6adce47cbdd86198693e970790368b795bd785640a3b3a0a4`; original NZ262 UI VM PASS SHA256 `aeba250c50eefe577155db868e4b0a73e1b0d34cc9fca3dcbd8a3e4fa0127159`. Each exit0; not browser, not native.

## Integrity / disposition

167/167 staged Git blob hashes identical pre/post across all tests; ordered Git manifest SHA256 `7d218bef014913f2ef2106cce5a4ebf2134921779182f1a01c5084ef58b8d6a6`. Baseline 148/148 exact parent stage pre/post `bcb742e45c9b6368b6dcfa3d5eab6ad00eb8306118771712193be6207fe2ab8d`. Raw SHA256 source+guard+runner+config 170/170 pre/post `87377c66e7db2e5937de578dc4a12efa6f94a2fbd3e1dd83b6a39574f823c156`, raw guard `0c421a323b797d2f4c551ee536995f18511de15ace7e515800f6c2aad66d5b06`. Intermediate supp1 guard `6d9bf190040c8e4c0f388b418107af920843333a7d1e098b03f82fdf329069bb`, manifest `de1f2a7495b1af5643f02c65a82cb1325378ffc4fbc8015e7db7d21a6a995cf1`. Corrected guard source+runner+config+stage 170/170 pre/post full qualification `710e3ecf48c0c3f65e86d80ba060cc418334a4eb9c187ef424649e1406be9eb2`, guard `20a4caf093065e1a79862f2ace7fd37c711343564639961aff43e063be03830c`, baseline guard `5e17c6873ab859ef6dc9d3300b7669abf4c53c9769c580fa3eb053e1c7c99165`. Runner `3edf99f58adfba67eaf9fdb370a3a498d1443b044245cf2524891fa04be8288e`; final selector shell `f4fffbb34e527b7636b99eb2bf4e763e971c54e755df5d9b38b7b222352c4fb6`. SHA256 transcripts are recorded above, not claimed independently rerun. No original tests changed. Temporary stage intended for cleanup after verified GitHub delivery.

Only scoped offline fixture-mode coexistence for independent review. Public scanner gate HOLD; actual scanner, effective binary/rule/egress/OS/process ownership and cleanup, physical antirollback/STOP, account/REAL provider, continuation ordinal3/4, project native/profile/browser/live mode, learning, combined launch, CI/PR/merge/main and activation remain unqualified/HOLD. No I5 implementation or new operator decision. No false all-green claim; raw adapter/Pairing/Dispatch and historical guard limitations retained. This is not transport receipt or independent runtime acceptance.
