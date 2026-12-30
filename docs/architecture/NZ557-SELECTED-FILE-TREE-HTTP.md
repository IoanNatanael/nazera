# NZ557 — selected P file-tree metadata HTTP

**GO_SYNTHETIC_SELECTED_FILE_TREE_HTTP / HOLD_CONTENT_IMPORT_UI_NATIVE.**
NZ556 is the actual qualified disposable POSIX root port, not general
filesystem authority. NZ366 Files rail and NZ367 Slice B are the motivation.
This increment adds only a private authenticated bodyless GET. It does not
ship UI, file contents, import, downloadable artifacts, write, index,
provider, native or execution access. No real client root or Windows proof.

## Contract

- Canonical GET /api/projects/<p>/conversations/<c>/file-tree/<revision>
  optionally followed by 1–5 exact relative portable tokens. Lowercase
  32hex IDs, canonical decimal revision 0..2**63−1, no leading zeros,
  root has no suffix, no query/percent/slash aliases or trailing slash.
  Shared pure grammar moved from NZ556 into http_routes; the original
  listing uses identical rules. No POST or alternate content endpoint.
- Dedicated branch runs before generic project lookup; actual Handler guard
  checks Host, Origin exact same host (if present), Sec-Fetch-Site allowed
  same-origin/none/absent, one paired X-Studio-Token, no duplicate headers,
  bodyless length absent or exact 0, no Content-Type/Content-Encoding/
  Transfer-Encoding/Expect. Existing canonical STOP and unrelated routes
  are unchanged. Only the new orphan attribute is added to existing C
  exclusion lists; no new HTML marker. No generic P/C or execution fallback.
- Trusted in-process _bind_fixture only: frozen Binding ties server, exact P
  read pointer, paired token and tuple of 1–3 exact Slot(owner,approval).
  All have independent owners and approval IDs, distinct approved relative
  dirs, same p/c/revision/generation/Store/lease/pin/root/pair/anchor/latch
  and verifier/exclusions. Metadata-only shape/observations before publication,
  exact registered weak pointer plus server attribute; no minting from route.
  Orphan/missing/mixed refused, replaced or removed observed binding is sticky
  denied; no rebind of the same server. Capture selects exact combination
  before any selected owner/root/DB/scan. Unknown combination uniform fixed
  404; missing/invalid binding/mixed 403; stale/replaced/STOP/loss 503.
  Existing export denial 403. All negative bodies no metadata/partial rows.
- Shared private tree._checked_tree owns all original root/ancestor/selected
  descriptors continuously. It executes original first checked selection
  transaction, then first metadata scan in pinned chain, second protected
  positive checked exit, exact original synthetic export guard on names and
  whole result. It yields only a temporary immutable FileTree result and
  release closure: active in exact context, once-only, same result pointer,
  no raw FD or authority returned. The old list_directory invokes this
  release directly and returns only after positive close; old interface,
  scope, two scans, three checked exits and fixed HOLD semantics preserved.
- HTTP execute validates exact typed ordered entry schema and bounded bytes,
  captures immutable raw JSON, then **still inside that same _pinned
  context** invokes original Handler.respond. The existing actual
  export_guard.permitted precedes the existing 200-only draft_fence.
  That fence verifies unchanged registered server/read/token/slot/owner/
  approval and session, current protected owner/lease/pin/latch/STOP,
  actual third checked membership/revision/root/pair/anchor read and
  checked exit, same chain and safe aliases; second bounded actual
  metadata scan matches initial complete fingerprints. Final exact
  per-entry stat and linked-directory fingerprint after last owner
  callback. No reopening the selected directory by ambient path,
  second original listing, or additional content access. No fallback.
  Closing context invalidates release. A failed fence yields fixed 503
  before positive response. HTTP export refusal yields fixed 403; no
  positive release. Wire/close loss closes connection, never a second
  response or replay; no claim that wire delivery and filesystem
  state are atomic or that a successful response can be retracted.
- JSON only: status SYNTHETIC_FILE_METADATA_ONLY, operational_authority
  false, ordered entries [{name,kind,size}], directory size 0,
  max128 rows and 32KiB; no IDs, paths, hash, grant or attachment.
  Existing no-store/nosniff/no-referrer/CSP. Root proof and owner remain
  exact NZ556 trusted fixture interface. Actual export in tests uses
  existing permitted/contains_secret with fixed synthetic known_secrets
  seam; no credential scan or lookup. No new export authority.

## Actual scoped HTTP evidence

Three independent approvals within one current selected P binding:
Alpha root4 (A.txt3, empty directory, sub directory, zeta.txt6),
sub1 (child.md5), empty0. Three actual socketless HTTP 200 responses;
same physical selected fd open during actual Handler export, first
target scan and exactly two checked reads per route before export;
nine checked exits total (third per route after actual export).
Descriptors closed after response; no writer/content open/draft or
message read; no peer enumeration; DB/anchor/rows/file bytes/inode parity.
Distinct fresh Beta binding yields peer-only.txt12; under Alpha that
foreign scope, unapproved relative dir/case or revision yields identical
404 before owner. Actual 128 rows accepted; 129 yields fixed HOLD.

Negative oracles: strict auth/framing/malformed/POST, missing/forged/
replacement binding and sticky restoration, mixed C/D/closing/STOP,
wrong independent slots, forged result including otherwise valid-looking
changed row, nonbool integer checks and duplicate entries. During actual
HTTP export replace selected file with identical bytes/new inode, root or
child; rotate token, remove/replace slot/read/server, drift owner, latch
STOP or closing/mixed marker. Actual final read exit loss after third
read; all return only fixed HOLD or export denial with no metadata.
Entry-only mutation after second scan caught by final exact stat.
Actual simulated wire write loss emits at most one header and no metadata;
simulated cleanup loss after full positive write closes with one response
(no retraction claim). One-shot fence refuses second invocation and
invocation after context exit. Original 17 NZ556 direct tests remain
unchanged and run, including old 128/129/link/FIFO/late drift/refusal.
Original project read, draft, context and STOP tests selected unchanged.

Limits: same UID adversary, bind mounts, physical root/ACL containment,
native Windows/reparse qualification, real filesystem client access and
atime preservation are NOT qualified. Actual socketless fake transport
exercises protocol logic only, not listener/browser or wire atomicity.
No actual operating system socket, inference/provider, credential lookup,
model/process/native effects. Next separate incremental UI rail, not
content/import capability.


## Exact final verification

71/71 actual selected tests: 14 new HTTP, 17 original NZ556 direct,
20 read-only P, 8 draft, 7 context HTTP, 2 STOP, 3 original bounded
owner/metadata. Zero FAIL/ERROR/SKIP/audit denials in final campaign.
Linux UID1000, CPython3.12.16/SQLite3.55.0, env-i, UMask0077,
-I -S -B, read-only verified source, audit before product import,
90s per selector, separate fresh disposable synthetic profiles. Original
socketless app fixture stubs only unrelated runtime services; existing
context HTTP app import needs equivalent inert service stubs;
actual Handler/route/Store/tree/export boundary executed. No network,
process, credentials/providers or native from product. Audit guard
SHA256 ecccd8799c13fb344c60b2abc2ddc71dd0f7a4b04b78dda414b9d60de826c678.
Only final-source logs below counted: earlier dev positive and 66/66
development campaign were separate fresh fixtures before final
capture pointer pins and added two oracles, not reused.

Exact parent dd7959b23c2874ba44b3859d2280f3a331f99d13; 156 staged original
blobs checked pre, 153 unchanged original staged blobs checked post.
Three permitted M and three A only. No original tests or static edits.

|Path|Parent Git blob|
|---|---|
|app.py|933c5795ddc6cc54f9d5e1db4088c6183ccad4b5|
|http_routes.py|c83042407eb5f2a62a869001803e61dd97264728|
|project_file_tree_fixture.py|92ca9f36e285241ecfde960ab481c9ec9982ea87|
|tests/test_project_file_tree_fixture.py|ce2a1012b651cdb1099023019741117e0de6cc06|
|docs/architecture/NZ556-SELECTED-FILE-TREE-FIXTURE.md|17f4bd2e13eb37dd7f281bb1478aa022aa07c761|
|project_context_preview_http.py|01af6dd55f5919da3a76e0cb0de3f559393a024d|
|tests/test_project_context_preview_http.py|1b3917862796a2043ad000c3805d58e496c1f302|
|project_read_only_http.py|839772a2c099072f7136e55c6943f27782b0d815|
|project_scope.py|3f5184b5c28a1cc0b9392952db1a757599524838|
|project_native_transaction_owner.py|c785bee443620d6032ec731756f7510d1a2cd448|
|safe_artifacts.py|dfde55929f72728331c4924f41b75a843edbe1d5|
|docs/design/NZ366-PROJECT-CONVERSATION-UX.md|8f46828579a74b74c49bb05ce1b144beea84ad29|
|docs/architecture/NZ367-PROJECT-SCOPE-CONTRACT.md|d88588198b55e6abd4843d94d0d8076f80424949|
|static/index.html|fd704e22b50447f9a322a02b00c6b6c923b23051|
|static/style.css|1682f2ea2966ddbdb8d26217191391d9e6cc1c6b|
|static/ui.js|3907f26fe3d66fae5774f3af8ab9c7634f2e4b35|


|Changed/new source|Candidate Git blob|SHA256|
|---|---|---|
|app.py|c6578caeab8c178e16d2b6207af16279ec51330c|2a8ea206676ff325be9ae90e7bb694669329642e123189bb238f6a4d719c0739|
|http_routes.py|e6c4cf6d0e216deebf31c7eb5b2dbab49d8cdbad|736272159f704f3af1a7e2646c0fd1497f804151b2db2c13b3561e5291e761e2|
|project_file_tree_fixture.py|6ee62ab4f114cf0c3bae865b2defb79ff50e2d8f|06734e91f1517a2463348b275ed3e8df937dd310e0793c0027044370eda06888|
|project_file_tree_http.py|da49face0327fcc2f3799152ff01a7354db08f63|e8637b4a0a7488d350649a2a8104822fa355f375723164e93198d882a9189455|
|tests/test_project_file_tree_http.py|2876be3903c5e1c4a693b6c466a3a35baa946034|bf2706df76961d8beffc68036c35a91c63e85ba0336328ca307e7e3138bc6b76|

|Log|Exact selector|PASS|SHA256 raw|
|---|---|---|---|
|final_new1|test_project_file_tree_http.FileTreeHTTPTests.test_h01_actual_get_root_child_empty_same_descriptors|PASS|2b51a752eda4a87d9c49d8464b59bcc3a4ba104d5d012031f29a7dd4cc319e5f|
|final_new2|test_project_file_tree_http.FileTreeHTTPTests.test_h02_peer_scope_before_owner_and_fresh_peer|PASS|c21c64cb59fc7fae2ced030d9cf9ca62c1af7597d344faffc98d0c13955f0473|
|final_new3|test_project_file_tree_http.FileTreeHTTPTests.test_h03_auth_route_and_framing_before_io|PASS|840fd92540aae0cfdfc218701ba633c35c11628a8c4bb002761face4ea3179b0|
|final_new4|test_project_file_tree_http.FileTreeHTTPTests.test_h04_binding_replacement_orphan_and_mixed|PASS|dd4a6793ae0253add8dcce2f2d328d38ce3aab9d2cfc0b3f32e22c567d8d65fc|
|final_new5|test_project_file_tree_http.FileTreeHTTPTests.test_h05_128_and_129|PASS|95c623341c8bc6d8b9edc3826ca9796a10fa7fc11c7bb221e61fd23287cdba9a|
|final_new6|test_project_file_tree_http.FileTreeHTTPTests.test_h06_actual_export_late_inode_root_child_drift|PASS|9966f092f7d2078ffb86c8892439877ee888b297a27895fd024ff7a02dff05b2|
|final_new7|test_project_file_tree_http.FileTreeHTTPTests.test_h07_actual_export_session_owner_stop_marker_drift|PASS|b9ecb497cf1b89866ab6d7c35cdfd3e59ae53a24eb8802bfd659f2873b141986|
|final_new8|test_project_file_tree_http.FileTreeHTTPTests.test_h08_actual_export_denial_and_final_reader_exit|PASS|ff394a7b55bbbbf0459b0c7f03963cb34e4b99d40b6c68a5c8893763b7cbda20|
|final_new9|test_project_file_tree_http.FileTreeHTTPTests.test_h09_forged_entry_candidate_cannot_release|PASS|cdfd7eae196a5e9853714dfebb00557fa844dd019c4ae81bc6c950582a7c8864|
|final_new10|test_project_file_tree_http.FileTreeHTTPTests.test_h10_wire_and_cleanup_loss_no_second_response|PASS|5b573b25644dcf6dd8170a8304edb3b63bc8c072e775f177d3b4b5018ada74ff|
|final_new11|test_project_file_tree_http.FileTreeHTTPTests.test_h11_release_once_and_after_exit_denied|PASS|111838fa45a1a18a4902503125d3f1c861151a1345e3468727689be57b82d6bb|
|final_new12|test_project_file_tree_http.FileTreeHTTPTests.test_h12_stop_before_io_and_orphan_c_exclusion|PASS|d4a1b5400d849db3369696cedea8c833ee65d62cf5da63b83b9f21a7b9a36e36|
|final_new13|test_project_file_tree_http.FileTreeHTTPTests.test_h13_invalid_independent_binding_before_owner|PASS|bfcb8bc65b47214723107dc38381bea0758b11810104094fc9915a27b9d326d9|
|final_new14|test_project_file_tree_http.FileTreeHTTPTests.test_h14_entry_drift_after_final_scan_before_wire|PASS|52bd54bca3378ea20e242c3103b0ed54f315ea47a7c1ecaead2e547673b3b1bd|
|final_direct1|test_project_file_tree_fixture.FileTreeTests.test_01_actual_two_projects_root_child_empty_no_content|PASS|79337a2effd1f0d079d703164246e0b464ed024635ffb0a616ae68623dfb41c0|
|final_direct2|test_project_file_tree_fixture.FileTreeTests.test_02_foreign_and_unapproved_before_owner_root_io|PASS|003ed6e3184f22643adb26d705781a97e9bc4527240871f811f1745054451a62|
|final_direct3|test_project_file_tree_fixture.FileTreeTests.test_03_path_tokens|PASS|406cee6321b1f8d56eb63eb030689de86a7a0dc06984688bf66b2ac101967763|
|final_direct4|test_project_file_tree_fixture.FileTreeTests.test_04_bad_names_case_and_hidden|PASS|53a3d3f3a36a9f0ce0243043fb819e6da248d9a7c272bf0c476669e359fb1e07|
|final_direct5|test_project_file_tree_fixture.FileTreeTests.test_05_symlink_hardlink_fifo_no_content_open|PASS|fe6917c17e823d41f6d119ee59f74f152a7345475dee3130605894e2dc4ecf99|
|final_direct6|test_project_file_tree_fixture.FileTreeTests.test_06_exact_128|PASS|5f00c386782faea555b2b5dbba7c80bee63d04cd9907a37e4079ec9a80e083d2|
|final_direct7|test_project_file_tree_fixture.FileTreeTests.test_07_129_hold|PASS|e4911199645968869a3d04e74f33c2e2f7cda7b571257a012ae07b4d488ac7c1|
|final_direct8|test_project_file_tree_fixture.FileTreeTests.test_08_root_and_subdir_replacement|PASS|5db699fc88a8063cbc17234a17b870ce2169fe0d4475c875978ebb26d3cda75b|
|final_direct9|test_project_file_tree_fixture.FileTreeTests.test_09_late_drift_during_enum|PASS|8fa2e7a985cee078a6074db71735f9bda057d4c41f86e5abf05590f5b1d52993|
|final_direct10|test_project_file_tree_fixture.FileTreeTests.test_10_owner_stop_and_mixed|PASS|8bb34610b9aa96721d1dbfd13368b71a80f282c5dd2b34813481b7c7deb11515|
|final_direct11|test_project_file_tree_fixture.FileTreeTests.test_11_late_owner_stop_export|PASS|e482e43e85cd75e768d1f96d9c35ee8326679b2e3401a05699d04ac45f5309dd|
|final_direct12|test_project_file_tree_fixture.FileTreeTests.test_12_checked_exit_loss_before_and_after_enumeration|PASS|dd19dd03113dcd168038af7cc68c0f04057b80ea478a7ef0cc7a6f7db3adddc1|
|final_direct13|test_project_file_tree_fixture.FileTreeTests.test_13_stale_revision_pair_and_root_proof|PASS|0e75f85282e384f4110de6c766226e1f0e57e707c2567c231f1a47fb3bb9d27c|
|final_direct14|test_project_file_tree_fixture.FileTreeTests.test_14_late_same_bytes_inode_and_stop_marker|PASS|36e4335d30992f668e2a0c6c7fae6fa1cd0a8b7b967d12fe77f7476e4c299bcb|
|final_direct15|test_project_file_tree_fixture.FileTreeTests.test_15_owner_observation_anchor_and_unbound_guard|PASS|fe79c9940881865e047ea2bca9809872a944242b29eb3be31d6658134ee721b6|
|final_direct16|test_project_file_tree_fixture.FileTreeTests.test_16_root_and_child_symlink_and_wrong_identity|PASS|82d0e1abe97c95cb43f9d225928ee8108c6ad29efe82991e7d9ea5735d989286|
|final_direct17|test_project_file_tree_fixture.FileTreeTests.test_17_orphan_isolation_and_forged_profile_no_marker_io|PASS|42f232896517d7b900d6cf40a67c60cb7a00b563c00716d5edcd1262f8db9c7a|
|final_read1|test_project_read_only_http.ProjectReadOnlyTests.test_exact_project_inventory_and_detail_no_root_metadata|PASS|477f126f8f72a6329e18dd841beba1b78d359ad4c47af30a31be399e4f21eaba|
|final_read2|test_project_read_only_http.ProjectReadOnlyTests.test_exact_conversation_inventory_scoped_duplicate_names_and_empty|PASS|2687dc749c35e7e83cce10e4d75c78d064a3141ffa19a51ea5ec03cd7c61a921|
|final_read3|test_project_read_only_http.ProjectReadOnlyTests.test_exact_selected_messages_no_draft_read_or_foreign_data|PASS|6e39bebbc11bb74c5b9a7d4e4f08a72eda3e19124d1a4cd1c5002651c469c64d|
|final_read4|test_project_read_only_http.ProjectReadOnlyTests.test_not_found_same_fixed_body_for_wrong_project_unknown_conversation_and_project|PASS|461697cb75eddc23ab7a1084f90c9743b021509e51e43bc9a6545c220707d75b|
|final_read5|test_project_read_only_http.ProjectReadOnlyTests.test_missing_root_status_and_scoped_hold_no_content_or_foreign_root_oracle|PASS|05ee58dc920282c5692745c039cfac2781a57ea8feb86e22417207c5b28c9280|
|final_read6|test_project_read_only_http.ProjectReadOnlyTests.test_root_verifier_exception_sanitized_no_echo|PASS|8b2241abca95a773cc5d0240dde6225a072895a088b82d1a18aaa287bbb73a49|
|final_read7|test_project_read_only_http.ProjectReadOnlyTests.test_default_off_and_untrusted_injection_no_database_access|PASS|708933f6134ffe8613d9019fa3b88f3c75975e0a2e75dcbe5198bf7fad54ee86|
|final_read8|test_project_read_only_http.ProjectReadOnlyTests.test_unbounded_mode2_and_mode1_rejected_before_projection|PASS|1c9a95da6559af1ec2c4f1f1c33cc1cb55512dbaa1669eaf4f686c266e76037e|
|final_read9|test_project_read_only_http.ProjectReadOnlyTests.test_poisoned_binding_denies|PASS|6be1b7474c6e7fc5f3d0bc6bcc8805e12aacdd8ffc96459ab7e5f51fb87c6dc2|
|final_read10|test_project_read_only_http.ProjectReadOnlyTests.test_invalid_missing_duplicate_tokens_refused_before_any_fixture_call|PASS|8df4f558a8a80821b2e8b1d4214910c1b1c661e19d39dfe76857c5567d97f26f|
|final_read11|test_project_read_only_http.ProjectReadOnlyTests.test_host_origin_fetch_site_and_ambiguous_headers_rejected|PASS|dd5d9758893e170da401c750ad9d6790209f51c50c88f9312bef2dbec75087fb|
|final_read12|test_project_read_only_http.ProjectReadOnlyTests.test_exact_route_allowlist_no_encoding_queries_or_extra_routes|PASS|8ec25d32def2bb26d0087ca5c28014fded3e5d582da8452162a7a8a32d6a9d73|
|final_read13|test_project_read_only_http.ProjectReadOnlyTests.test_get_body_transfer_encoding_and_post_denied_without_mutation|PASS|19cb633d057b8b4ca8b0995d8faa72a55662bb58940122c6b39ba179c5ae9709|
|final_read14|test_project_read_only_http.ProjectReadOnlyTests.test_exact_encoded_256k_cap_and_overflow_no_partial_response|PASS|8a74464ed0a688808e6df3dcc2cb9885eee13bf654929c97f49cb36896c9810b|
|final_read15|test_project_read_only_http.ProjectReadOnlyTests.test_actual_export_boundary_called_with_exact_bytes_and_token_refusal|PASS|5550d868ea98bef19b93146d57895c95201bed0e7752e43b8eb66c6a8a4b6339|
|final_read16|test_project_read_only_http.ProjectReadOnlyTests.test_reads_keep_anchor_exact_db_rows_and_ledger_no_mutation|PASS|af4af87df11acbd9f0f6d4bf6689ce9588e53c5fb9201238329d7a90c92a7d26|
|final_read17|test_project_read_only_http.ProjectReadOnlyTests.test_anchor_tamper_fixed_hold_no_data_and_no_repair|PASS|43d0172d35390c295bfae4861691bc72f5b2999cbf97f137c0b76d11f5d5dc8c|
|final_read18|test_project_read_only_http.ProjectReadOnlyTests.test_pairing_stop_latch_and_globals_unchanged|PASS|3745d2487f2aee02f37c073fbd0fd1b04bcf10dbb70aa80ed234f94a9d92918b|
|final_read19|test_project_read_only_http.ProjectReadOnlyTests.test_owner_lock_loss_checked_before_read_and_no_other_store|PASS|b7b741a1cc8a17d332a13d76fce8661ffe5bc6609eff911218b6c6d3ca194ea2|
|final_read20|test_project_read_only_http.ProjectReadOnlyTests.test_protected_read_exit_failure_no_success_bytes_or_repair|PASS|3bd9c6de6d90bcfca9e14a6ff700ba08cf76e7b88add1ef62c0f9cc48f8edc72|
|final_draft1|test_project_fixture_draft_http.DraftTests.test_selected_save_reopen_empty_and_unchanged_old_projection|PASS|255915b2bda84ed3eafb192c67e7201dc43170f3b5871e4d85d0205b956affdd|
|final_draft2|test_project_fixture_draft_http.DraftTests.test_wrong_pair_and_stale_before_content_or_root|PASS|a7dbfb7c50e60094bcc4e9e7f541ce2ea99d821b72209b1d5c1e57e099ceda54|
|final_draft3|test_project_fixture_draft_http.DraftTests.test_strict_json_bounded_maximum_and_empty|PASS|423399f4bc8ecc415a2114dfa4159e8c99e1ba8a3d167657aa0d6174ff284f6c|
|final_draft4|test_project_fixture_draft_http.DraftTests.test_framing_offline_auth_and_canonical_route|PASS|711da2f27f9053b3dfd5cdb2e01dadd27d4572bb987a8c16f7e8f01195844d0b|
|final_draft5|test_project_fixture_draft_http.DraftTests.test_independent_binding_stop_and_c_exclusion|PASS|98022c5b445ee1d0d8887890bec4a8e0b16bf3652964a568269049ce8d1a437c|
|final_draft6|test_project_fixture_draft_http.DraftTests.test_stop_before_commit|PASS|5b80190496f38dc692aa0de0e1103eea1133e147a8559eabf12ec7973678dc70|
|final_draft7|test_project_fixture_draft_http.DraftTests.test_get_export_stop_fence|PASS|2ee45e01930b31f44c1d637e33e65220f5c61093bb6c33f88f8d32c891c49fa6|
|final_draft8|test_project_fixture_draft_http.DraftTests.test_postcommit_uncertainty_no_retry_and_previous_contracts|PASS|28a71ae251ee5cf9de187ae4155e4a4de93d32ea08d0b4835229a6ab4e776bbe|
|final_context1|test_project_context_preview_http.ContextHTTPTests.test_exact_positive_only_public_metadata_and_no_effects|PASS|50abffc7ab823890ddce6dda366328f3ec8cf0a68a80fce8282eabd0c2cc3974|
|final_context2|test_project_context_preview_http.ContextHTTPTests.test_wrong_route_target_before_owner_and_actual_wrong_composite_before_content|PASS|e1f7da553a91ae46771aa7fbfa8e9696a5d4d55f0d7ce706c45e4567a63c3886|
|final_context3|test_project_context_preview_http.ContextHTTPTests.test_default_mismatched_read_owner_stop_offline_and_c_orphans|PASS|1d51c14d714d3fd396b3e1bc5f0013d11d5b30ad084f3aed0ef39279e513348d|
|final_context4|test_project_context_preview_http.ContextHTTPTests.test_wire_auth_and_framing_before_compose|PASS|bf909690604eafcdefc057a1865507ad53e6ba4fe5785cef693e587f2731230b|
|final_context5|test_project_context_preview_http.ContextHTTPTests.test_malformed_overbound_result_and_no_fallback|PASS|399b7c6960f17c14f66174de7a6ae2a21f9b6437719af08be1929481330403d7|
|final_context6|test_project_context_preview_http.ContextHTTPTests.test_post_compose_session_owner_pin_stop_drift|PASS|f5f79421a4f399bf867f62ea1518aa16965e48a11e65e70de8859a04ebdc87cf|
|final_context7|test_project_context_preview_http.ContextHTTPTests.test_after_http_export_final_fence_and_existing_denial|PASS|7959f2f8ef51d6ce945228a0f46bdb35587d5a547443c9bbd3d5058af3dd5c51|
|final_stop1|test_stop_admission.StopAdmission.test_h02_01_saturated_ordinary_authenticated_stop|PASS|558430c205d3b569c8d2d4faa9af0acee6c2c2f21a07f779cb361456a740df78|
|final_stop2|test_stop_admission.StopAdmission.test_h02_14_ordinary_route_and_ordinary_stop_parser|PASS|cf6f7c88ecc28d1c5ecacabb94b7bf06c87fc8ea676e82bc4aa0dc567e8df682|
|final_bounds_test_policy_pin_lifetime_and_no_unselected_or_conflicting_owner|test_project_metadata_bounds.BoundsTests.test_policy_pin_lifetime_and_no_unselected_or_conflicting_owner|PASS|59dd977c38b170e9000861b664fff7c76e80d24d191ed11ca8149bce5a85d4bb|
|final_bounds_test_draft_replacement_subtract_old_and_append_clears|test_project_metadata_bounds.BoundsTests.test_draft_replacement_subtract_old_and_append_clears|PASS|8f8ffaf8198c58bfc631d437442c19068dc8931de21d882422b471db50a07ea1|
|final_bounds_test_already_observed_latch_aborts_valid_edit_without_publication|test_project_metadata_bounds.BoundsTests.test_already_observed_latch_aborts_valid_edit_without_publication|PASS|b59a81ec70254598a5e9fcb9b290934a0e0042172906dafd313c083b2566eff5|

Learning OFF; Restricted; Free-only; Decision2 OFF; Capture OFF. B467 HOLD, I6 UNKNOWN/HOLD NO_REPLAY. No launch, native, main, CI, merge, repin or activation.
