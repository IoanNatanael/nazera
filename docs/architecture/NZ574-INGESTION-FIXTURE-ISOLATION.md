# NZ574 — Ingestion fixture isolation (test harness only)

**GO_SYNTHETIC_INGESTION_FIXTURE_ISOLATION / HOLD_AZURE_REQUALIFICATION / HOLD_REAL_EMBEDDING_RUNTIME / HOLD_R2.**

Exact sole parent: `231e17da75e756bf19dae511e917d693eeb7863a` (NZ573), parent tree `25381f52b5f3b2f920e518ee84036b6ffc15ec18`. Source NZ573: 688/688 original Git blob bytes and modes recomputed before editing. Exactly one M `tests/test_project_selected_source_ingestion.py` and one A (this evidence document). Test original blob `e42d74059992ab6434967ce40b31fe1ee8d2cee3`; new blob `c69bc66ed5e3bfc662c243bcc20fe90f00519f8f`, SHA256 `4979c52a74417fd93c9df1e909fa9418d4b66f05e23038e6ed18927a6eef4971`. All 687/688 remaining old blobs byte/mode exact, 689 final including this report. All product code byte-identical, including `project_selected_source_ingestion.py` blob `ac6cd656e98fa8c2cdca847885d06e7c1bab6423`, `project_memory_scope.py` blob `f65ad1379e1abe7b7b8581a010f4504d1e20bd21`, original source preparation blob `6b7ca8214787e563805207e6c07651e16bf541b3`, and original NZ573 evidence `docs/architecture/SELECTED-SOURCE-INGESTION.md` blob `3cb75192fcd89246c6093cf9a66f62c5710ea6b8`. Original 24/24 source refs remain intact in accepted contract; no alteration to product controls, old reports, source, schema, owner, registry, API or runtime.

## Historical F01 and correction

NZ573 worker 143/143 and independent Dot 143/143. Separate Azure actual 14 PASS (including A36/B58/multi2049 positive journeys), first failure at original selector 015 `test_ing15_vector_invalid_no_rw`: A0 origin assertion, first subcase passed and four failed; remaining 128 NOT_RUN. Historical raw SHA256 `6d7c0ceb2ade25432223cbd44fcfabc6213d628137fb2cbf61104b280a1f1c81`. Independent distinct A0-only diagnostic observed first positive A0/no writer; after disposed first fixture, a fresh different pin recycled semantic database (dev,inode,uid), with the original _INODES witness still retained. No second capture, no append. Diagnostic raw SHA256 `e617202e8384a8e56cc21c63953946908b7cac90f1e1ad434cb80377d5b8b599`; diagnostic source SHA256 `40fe51f68d1833307a340cd7e2296f5acf9e66d613aa62c9c3d68b76758fc83b`. This is a demonstrated likely portability/lifetime cause, not proof of exact internal cause of the original disposed profiles. Historical FAIL is retained, original selector never re-run, no adoption/replay of old profiles or effects.

Correct test fixture lifetime rather than relax product: preserve `_INODES` and `_SLOTS` exact, never clear/reset/evict/rebind or replace policy/identity evidence. Original six methods each contained multiple fresh fixtures in one Python process. Selectors now independently enumerate one original case each. 17 replace 6, 29 original direct methods and all other code exact, hence 46 direct lane selectors (previously 35). Independent static AST comparison checked the entire original case-body AST equal to each new case body after only fixed iteration binding and method naming; retained original `subTest` label, fixture preparation, assertions, real fault injection and all loop domains, positive boundary statement body exact. Source text of all unchanged methods identical; non-split code AST exact. No assertion weakened, skipped or moved to an unexecuted helper. Run by exact selector, not entire class or inherited test discovery in a single process.

### Case mapping (original NZ573 line numbers)

| New direct method | Original method | Exact original case | Original lines |
|---|---|---|---|
| `test_ing15_bool` | `test_ing15_vector_invalid_no_rw` | `cases[0]` | 441–451 |
| `test_ing15_zero` | `test_ing15_vector_invalid_no_rw` | `cases[1]` | 441–451 |
| `test_ing15_nan` | `test_ing15_vector_invalid_no_rw` | `cases[2]` | 441–451 |
| `test_ing15_inf` | `test_ing15_vector_invalid_no_rw` | `cases[3]` | 441–451 |
| `test_ing15_dimension` | `test_ing15_vector_invalid_no_rw` | `cases[4]` | 441–451 |
| `test_ing21_source_collision` | `test_ing21_source_collision_and_global_pk` | `"source"` | 532–542 |
| `test_ing21_global_pk_collision` | `test_ing21_source_collision_and_global_pk` | `"global"` | 532–542 |
| `test_ing22_exact_128_selected_256_total` | `test_ing22_exact_128_selected_256_total_and_overflow` | `positive` | 544–553 |
| `test_ing22_selected_overflow` | `test_ing22_exact_128_selected_256_total_and_overflow` | `(128,0,4096)` | 554–559 |
| `test_ing22_global_overflow` | `test_ing22_exact_128_selected_256_total_and_overflow` | `(127,128,64)` | 554–559 |
| `test_ing23_oversize_db` | `test_ing23_actual_oversize_db_and_wrong_inode` | `"oversize"` | 562–574 |
| `test_ing23_wrong_inode` | `test_ing23_actual_oversize_db_and_wrong_inode` | `"inode"` | 562–574 |
| `test_ing27_after_metadata_sha256` | `test_ing27_wrong_independent_metadata_and_row_digest` | `"after_metadata_sha256"` | 624–631 |
| `test_ing27_row_plan_sha256` | `test_ing27_wrong_independent_metadata_and_row_digest` | `"row_plan_sha256"` | 624–631 |
| `test_ing27_before_inventory_sha256` | `test_ing27_wrong_independent_metadata_and_row_digest` | `"before_inventory_sha256"` | 624–631 |
| `test_ing30_expired_approval` | `test_ing30_expired_approval_and_sidecar_before_source` | `"expired"` | 670–677 |
| `test_ing30_stale_journal` | `test_ing30_expired_approval_and_sidecar_before_source` | `"journal"` | 670–677 |

## Actual fresh worker campaign

**46/46 PASS, 46 distinct actual process IDs, 46 single-profile runs**, zero audit denials. Explicit direct named selector per isolated process, distinct new TMPDIR/HOME, environment cleared except private synthetic root, Restricted policy/locale. UID 1000, Python 3.12.16, SQLite 3.55.0, UMask077, -I -S -B, 90s selector timeout, read-only source tree. Trusted shell lowers both inherited RLIMIT_FSIZE to exactly 12582912 bytes before product import, actual verified in every process. Audit requires exact single disposable nz556 profile path per process and only existing profile/workspace/studio.sqlite and profile/semantic/memory.sqlite (both observed per selector); rejects second fixture in same process rather than altering product. No network/socket/provider/credential access, subprocess from product or native invocation; no model, real data/index or runtime. This is cooperating fixture evidence, not kernel isolation or native SQLite VFS interposition. 688 exact tested source files before/after, SHA256 manifest `7ea37e322173a839be2bfccf5b68d923ad1ab0f7992b5908c39a1d421eedae39`. Each raw log reports Ran 1 test / OK / AUDIT_DENIALS 0 / PROFILE_COUNT 1 / both exact SQLite path kinds / verified resource cap. Old 108 original tests unchanged and independently Dot PASS in NZ573, NOT_RUN in this correction. 154 planned combined selectors (46+108), not 154 newly executed; no new Azure execution or independent Azure full pass claimed.

| Fresh positive | Bytes | INSERT | COMMIT | C hits | Final semantic DB B | Max observed journal B | Scratch upper B |
|---|---:|---:|---:|---:|---:|---:|---:|
| Alpha | 36 | 1 | 1 | 2 | 12288 | 8720 | 25260279 |
| Beta | 58 | 1 | 1 | 2 | 12288 | 8720 | 25260301 |
| Multibyte | 2049 | 3 | 1 | 4 | 12288 | 8720 | 25262292 |

One BEGIN IMMEDIATE and one source leaf acquisition+EOF each, independent expected rank and prior selected/peer/legacy, source/draft/ledger/studio/anchor parity and same semantic inode. Fresh exact 128 selected/256 total positive and both individual overflow negatives PASS; exact 8MiB positive, oversize/replaced inode individual denials PASS. Five separate invalid vector cases each assert real positive A0, HOLD append, zero rw opens and unchanged raw byte pin. Both collision cases, three digest mismatches, and expiry/sidecar cases each run independently with original oracles. Commit-then-loss and close-then-loss stayed UNCERTAIN with original no-replay assertions; actual verified rollback and STOP after INSERT checks PASS. Actual seven SQLite authorizer compile denials and original late loss/guard controls unchanged. No real embedding; prior separate 768d path HOLD.

### Nonsecret actual digest proof

**Alpha**

- post raw memory: `dc5ecf5165422a2fe2cd82709fcd8de9614dda943d2d7f701b82e9ac47772016`
- pre raw memory: `96cfea3c0cda4127f31d734a6ef377f9d6b89f5508b440d9871e136949e3ab58`
- packet: `274eba27427e9e273a13bf1a0aaed465fe77a329387e4ac95057b35721f9aace`
- complete post metadata: `7c0e3a247d5014fe623ecd9d9f81168061035db8f80d8c5f5d8073e882142fa9`
- post selected inventory: `be13bb72a72686b7de5d12938828d0334826b0bde02a63c8f8bdbb4b25b5eacf`
- row plan: `93ac451d10f7dcd40302bc72bd833688d295a6e2806aeadd9f4d46c72f4d91c9`

**Beta**

- post raw memory: `d3b6538f71fd5e8799fdd9592c59051c2768d7de5ba9a878ae6602d0330de4ad`
- pre raw memory: `f2ca51dba51ae8e75fe1fa0aaa38ff02aa7a9d9988bbb8bb68e5637e5a1f75a3`
- packet: `707510c07ad3c238f014fb1f41c9f2365557de36244c98a8aa49c75dc9f9486c`
- complete post metadata: `957629b87936ed42c632346172ca72336d3c4733be1330a175d80097b37b8440`
- post selected inventory: `5a3dc4d943033ffa6e653bdd12dc41147168cf36e7313ef8fd4e87d59c1cf7e4`
- row plan: `9a8f11c0c55935e6d9344c06e93c3963e4f36ff512cfaaeb2a0eb3aa9eb7f6e8`

**Multibyte**

- post raw memory: `65025871fb809334a5a0d28bfd3c8f2f385a6a6ddc1440098130a9a28f8f473d`
- pre raw memory: `db07c83f9030760d78a9950e1ebe685433faae4ce3c682b2159f20f3ce1f9758`
- packet: `b12e2e90d58d6afacb4a0d89abb9bb7bb2ee235bcccf9b45a4bff9252560efac`
- complete post metadata: `cb5950ef69616d8cdff0e0299299b3b21608398404bc75af37c67a49809b777e`
- post selected inventory: `419e35489034247df94a9189809858269f48ff946289d45f89e06505c78a2e76`
- row plan: `f509f8a4fd62ce0dba32042671d8778297f22da611eb34630c74722c8bf8e567`

### Raw selector evidence

- guard.py SHA256 `1e18b5b9217e4da6d20d5395974a91a7684b3c162e3dd4240ffb0eddef479433`
- run.sh SHA256 `de8992d830ff6a816509ce890a71c4b264767bfe4b044639b72ebb6e71329b96`
- verify_split.py SHA256 `40172fa78da06a9cae29a2f887556b3a736fb6dbc9aae7e2411425b59e85d4b2`
- case-map.tsv SHA256 `ecf88fd39cc6b90de154c9b2267f0e3b07f6371034f8fd2da7cd7af43e57962c`
- selectors SHA256 `1c1e326e65f44b3c78410508637aa467e5dfc1a22c118f43168d148a2eee7c07`
- results SHA256 `6f28874aac686eebff6bedcc54aba77d2b014d2cd75a504016271bb417cb5ccc`

| Exact direct selector (test_project_selected_source_ingestion.IngestionTests) | Actual seconds | Exit | Raw log SHA256 |
|---|---:|---:|---|
| `test_ing01_alpha` | 0.220 | 0 | `1277f8a50837fca152e1c21f77633b1bd331ff514dc75778538bd15c0d82d6ea` |
| `test_ing02_beta` | 0.251 | 0 | `19777e77faa70fa103650d897fa19ad86e2c148aee0b1e261ccf3524349762e7` |
| `test_ing03_multichunk` | 0.229 | 0 | `f3e19679e9b0c30e8ec0136a9708321d9a293e9dcb18a3cb8f4ddb727b32e97c` |
| `test_ing04_scope_before_owner` | 0.055 | 0 | `50f42df433c6c5cf86c049ca427f8456876d339c36406983317def385b9067d4` |
| `test_ing05_blank_chunk_no_write` | 0.113 | 0 | `6711de6ea3851531a282070bcaa33295cd72ac3c950ff2f65575b7a30442b828` |
| `test_ing06_no_reuse_source_receipt` | 0.072 | 0 | `7f3ad5dfa2a36ee3a72c5c898c024bcdbda591803871a4fae9ca406d4096644c` |
| `test_ing07_lock_loss` | 0.097 | 0 | `75409c777a111478ef86cbe0767d039842dbbfee7681199567e77e53ee927f3c` |
| `test_ing08_stop_before_append` | 0.098 | 0 | `f26ef27d8b4db27593cfbf2610dfebd71afb97215b9643e4d35696395d7ab452` |
| `test_ing09_trigger_schema_denies_before_source` | 0.058 | 0 | `e50dfc8e466aa8b55b01cd924b93e55f8580bff33aa1c10199b062d113c3cad2` |
| `test_ing10_actual_commit_return_loss` | 0.138 | 0 | `3654128eb004ccd23eb2cd5e8015e27b7648408e52fa1c702cc5e0bc84f5fc4d` |
| `test_ing11_actual_close_return_loss` | 0.115 | 0 | `1afad782c42b8903056ff9f2d8c65940c961afb4cdbead487f871c186e43236a` |
| `test_ing12_actual_second_insert_failure_checked_rollback` | 0.130 | 0 | `e8bf3c5a69fc84763d505282c950d8254049598928a9ed8838bff2f635fc5ecd` |
| `test_ing13_stop_after_real_insert` | 0.155 | 0 | `9d01a2ddccdcbe7c89828aa4d10a15fb2084a4a79061e87e93169eb974083da7` |
| `test_ing14_forged_equal_origin` | 0.089 | 0 | `a268ed560caa3b35c1960ef6b9ab3d923d7fb90b00baaca1438a673804a70adf` |
| `test_ing15_bool` | 0.101 | 0 | `b25b8f0959b98255978d26f938612ad8b228a1eacbfbf6c3dfa354efa95aad42` |
| `test_ing15_zero` | 0.112 | 0 | `ec9b8177961ab6c1ea8aca21aa78bc1d369fc9f36bd396cc3f4cebf5a576ca00` |
| `test_ing15_nan` | 0.126 | 0 | `26fcc1726a27adb5995bac27bc9a7fe8da0dd25d965e598bdab15c4c3c06e362` |
| `test_ing15_inf` | 0.095 | 0 | `d28d6529b66cf6065e26916b3855260f4c5d42786af81cd9f4e1cadcc19545ea` |
| `test_ing15_dimension` | 0.104 | 0 | `4fbab888f0e7f70c5d439c4b991c402b94db2434c43b13032df2e02dcd6260c6` |
| `test_ing16_scope_same_bytes_replacement` | 0.133 | 0 | `7c413aa3174d0151d76837ac9615a4042b4345f13ba49fd986345be49df1a781` |
| `test_ing17_envelope_denies_before_source` | 0.074 | 0 | `3c6f2ce4146f66467500539846e5854e797a11ef187ef52247dc9e745cc38d41` |
| `test_ing18_actual_authorizer_compile_denials` | 0.131 | 0 | `fc8d16e0bf3d306c5fc8f4511b3399de7c4e23337e260346a0aa036c405e83c4` |
| `test_ing19_late_read_owner_loss` | 0.173 | 0 | `bb565b7b5cabcdb0be8413512463b44163819a27e509cb223e4beaafa7d8b2c3` |
| `test_ing20_old_reader_same_layout_denied_before_memory` | 0.210 | 0 | `cdc10944f34c0016b785e5695c87b152a3a73b90745e1e7d5d082a3e33ff4f06` |
| `test_ing21_source_collision` | 0.109 | 0 | `d035690e22058258f3796214b5031c8651653d44a4e46586c3c0c3d32018ffe9` |
| `test_ing21_global_pk_collision` | 0.173 | 0 | `120ebf20668499870de49b468fb23529eb303715773ee8dd73a250e52658efb1` |
| `test_ing22_exact_128_selected_256_total` | 0.233 | 0 | `574f9dccb32a8041b987dd2bbc77821dc422f07da8d62e0f85b094312081490b` |
| `test_ing22_selected_overflow` | 0.138 | 0 | `480565d1ae5c2b4b08b01a420b32fe8d9f066f61840bbb9c98caecc2bf78a053` |
| `test_ing22_global_overflow` | 0.146 | 0 | `a583f4701f9811dd2acbbd3d1d177c7ecfe6074bf589f73fcd28c6981871e330` |
| `test_ing23_oversize_db` | 0.071 | 0 | `579e219c66025327248d03e8249355a1c43f9873ad90c670cd1d2fe2fc2614a2` |
| `test_ing23_wrong_inode` | 0.056 | 0 | `8f0d940ee3fb63c0bfa6a3a95f9b29b8b8222c6c1923104c8863894d51b485e0` |
| `test_ing24_mixed_marker_sticky_before_owner` | 0.051 | 0 | `17261f4bf0e8532f509246fd908bd5d34ee0dbfb64e13e265472b745a99c291d` |
| `test_ing25_reentry_and_foreign` | 0.088 | 0 | `67c16c7cad0c8762b5e5de1f5b2e5242ddaa67ccabda98db43c6a42a54db73d6` |
| `test_ing26_lost_postcommit_observer_spent` | 0.127 | 0 | `52fcdeb647c4623d4572e4d730e9bf836d46360a0936e990a7c8f4d7bf914867` |
| `test_ing27_after_metadata_sha256` | 0.098 | 0 | `f95a77b43db7b50d8573b986b33fabc514dc580f4e27bd8380264638c6e9aa58` |
| `test_ing27_row_plan_sha256` | 0.091 | 0 | `d88ff3a129e76476c589e04b1aa62b604c7773721b5bffeb6600add9c69d9702` |
| `test_ing27_before_inventory_sha256` | 0.127 | 0 | `b3c9e2b7cb57d75b2ff2b0233078b0842ff1091caea757ae8735d80073ca6bef` |
| `test_ing28_exact_8mib_existing_schema` | 0.346 | 0 | `444099797cf3d01ba1b2c721746967cb796b8b104bfb9052cf83f74f20161941` |
| `test_ing29_actual_late_source_owner_loss_after_insert` | 0.118 | 0 | `7d9f9451bcaf81ab01a3ff9ce4e2df89876d69d7aeea485a49f32761d9a8a82f` |
| `test_ing30_expired_approval` | 0.046 | 0 | `248398513ace513dce9b1137138c5bac65f559267d64f1a98278669cccbac4ac` |
| `test_ing30_stale_journal` | 0.053 | 0 | `7c73a899578f522763bb9ecedefa6296d616a43bad44073692d815a51908d3fb` |
| `test_ing31_actual_readback_close_loss` | 0.163 | 0 | `b96aa7e799e68c00465e699da6557d1a364d0a85c1f214015e99dea0a599baa2` |
| `test_ing32_actual_source_guard_denial` | 0.081 | 0 | `a66272f090c67fc1921f5b8d6b4d6e88abb5556cd3dd23bb9c68005e81bb5dff` |
| `test_ing33_actual_8mib_other_envelope_limit` | 0.047 | 0 | `55a90eebbf15d3dcd72f187e1f22d79f6ed3cdbbc07ef15d13171444fc492888` |
| `test_ing34_late_guard_revokes_read_before_sql` | 0.142 | 0 | `6138b337aec13da87a0fb8b52e1a0affb7ccc9d83dce8835633234fa0f9738df` |
| `test_ing35_late_guard_source_drift_before_rw` | 0.116 | 0 | `df12c4d6dbcd17907dbd718b1253527c0739fa544600cb04efb51d6acd8298ec` |

**Held:** fresh independent Azure qualification, real memory/index/runtime, embedding/model, provider/API/AI, client/root/native/Windows/WSL/browser/listener/HTTP/UI/START, activation/merge/main/CI/repin/payment. No external restore rehearsal implemented here; separate authorization. Learning OFF · Restricted · Free-only · Decision2 OFF · Capture OFF. B467 HOLD; I6 UNKNOWN/HOLD NO_REPLAY.
