# NZ155 — R2 input corrections (NZ153 F01/F02; NZ151 I08)

**GO_SYNTHETIC_CANDIDATE_SCOPED.** Exact parent NZ148 `7801146fe6eb97dc922d4f47561964b6ef50ca32` (tree `9d98df35a858918b303be557f668f4a46b55eb2a`), branch `candidate/nz155-r2-input-corrections`. No R3/integration/deploy.

## Focused delta

- I08 corrects only the final test query: `SELECT COUNT(*) FROM executions WHERE mission=?`, count exactly zero. Prior `start.assert_not_called()` and `classic_call.assert_not_called()` retained. No schema migration: NZ151 ERROR was the optional `result_binding` column missing before first execution, not a proven dispatch. NZ148 historical Windows preflight 0/47 and NZ151 46/47 remain unchanged.
- F01, engine.submit_manual: existing exclusive fixed canonical publication is a one-way boundary. Explicit fixed `classic_input_reconciliation_required` HOLD on publication error (including existence/partial result), post-publication stat/checkpoint validation, save or readback failure. Return only after exact persisted checkpoint readback equals proposed record. No retry, adoption of an existing orphan, deletion, overwrite or new authority. No second persist attempt and no invented durable marker if DB unavailable. If save failed before commit, old waiting checkpoint retains no input record; exclusive path is retained and both identical/different resubmission refused, no qualified download or execution. Normal start/retry still rejects waiting; submission never calls start. If commit actually succeeded but acknowledgment/readback failed, caller receives HOLD; future positive reconciliation must use persisted actual checkpoint, not raw orphan or assumption. No claim to distinguish physical commit uncertainty or protect coordinated rollback, no new durable latch. Same-user/host compromise or out-of-band removal is not covered. I11 mocks failed persist after actual private file publication, proves same bytes and file identity, unchanged checkpoint, no qualified artifact, zero execution rows and no start/call; retry same/different text both explicit HOLD, no persistence attempt.
- F02, engine._classic_context: for INPUT_ONLY only, append deterministic newline marker `[INPUT_ONLY trunchiat; restul nu a fost transmis]` when Unicode character excerpt excludes a suffix. Include marker in rendered_sha256 and final prompt_sha256 before binding, fragment_bytes/length/hash still exact consumed UTF-8 prefix, no suffix. Existing caps and routes unchanged; no claim to authenticate human input. I12 checks exact prefix/rendered marker/hash and full prompt binding, missing marker refused before callback, positive dependent leaf actual receipt matches binding and qualified output.
- Existing INPUT_ONLY semantics, no automatic dispatch, mixed R1 report HOLD and current dependency rechecks remain. F02 root prompt freshness remains UNCONFIRMED; no retroqualification of existing truncated-input receipts whose reconstructed rendering now differs. R3/review revision/manual authenticity/OS identity/CLE/native qualification not addressed. Learning OFF, Restricted, Free-only.

## Qualification

25 original source blobs (24 Python + UI) verified against exact parent tree and NZ148 reported SHA256, including secure_http.py blob `e513ae7986e8f0adc8d3e46061eb5426d6d1daba`. Exact 25 original source Git blob IDs below. AST compile all 24 Python + runner, 46 original test bodies byte-identical (37 B/C/D/R, I01–07/I09–10); I08 only SQL assertion changed; I11/I12 added. Runner exact NZ151 adapted only count49; guard unchanged. 13 in-test inert effect stubs, actual anchored ledger/capture under temporary private Linux workspace, no real provider/network/socket/server/credential/lab/subprocess/native/PC/WSL/CI/M130. Node --check parses unchanged UI; live UI/Windows NOT_RUN.

Single Linux Python 3.13.5 -I -S -B campaign: **49 collected, 49 bodies entered, 49 PASS, 0 FAIL/ERROR/SKIP**, 18.891s, Python exit 0. B18/C6/D3/R10/I12; JS syntax exit 0. Zero forbidden audit attempts, shell campaign exit 0. 26/26 pre/post SHA256 equal. No retry or post-test source delta. Publication candidate only.

## Exact staged original blob IDs

- app.py: ae5e290d183bd0b893c9ad91920bd1a7ffa2fff8
- autonomous_engine.py: 4b7a86ff6706eb65230a429950226219ec149eb5
- autonomous_tools.py: 3f429ebecff0c886fe24a0c082cd55c9335954b1
- cle_budget.py: a4eb9e978ed63dc391dc66520b90b484804f9a18
- engine.py: 8780abc430b3468f5e46eeaa1cb32a87e0e11f06
- engineering_specs.py: 83976472131ceb08b46e7edd5cf287edd2391e6b
- evidence_integrity.py: 961c675c3d18b029feb94ac84179d6f6a8b6caf0
- execution_authority.py: 3a18d376c868fe64fa13fbd0d9b7fdd824e2bf86
- experience_errors.py: eabdba12f90d5823392188de59e35f8ae6a48da5
- experience_journal.py: 43cc47b7922d65d7b5b3582b5ed3440cce0f7055
- gemini_api.py: a590083e81298659c8445fcaa8ece8e8b37f5bf1
- http_routes.py: e2c8bcbb890c3567da1333119152b81971f67b9e
- identity.py: e0293de7b9f44ac65fd6b5ebb2701997e57a60b6
- profile_guard.py: 4d9a34580383ef264a0a79c5c3efda6d6474be8b
- restricted_policy.py: f4ed54456b37e55617612e89a9b03c0a4590f230
- safe_artifacts.py: 067572cfa3a0fec37d0aa9e573d63299937fb088
- secure_http.py: e513ae7986e8f0adc8d3e46061eb5426d6d1daba
- security_control.py: 09abd43165a10844dd69cff7f1d711e4d1a3179a
- security_state.py: ce11e0755341166730ad4385883d8051106b92c4
- static/ui.js: e97dd8250c9338a592614460b0b947c88b124a02
- stop_signal.py: 00a61daab3bd85dfe53572ec146e9d4b692fec0d
- storage_paths.py: 2a74a54b2cd6e0c559ae2f75166f3c374b893f3f
- tests/test_artifact_provenance.py: e7c6deb7a63ee9d1c76ed168996ca1bd152245c6
- tests/test_classic_artifact_provenance.py: dbe7a5a353b32720150a3996670a54fb5315804c
- tool_ecosystem.py: a8171a6eb70db09b5e6ee73fbfeba94368dda337

## Exact temporary runner

```python
import sys,unittest,os,sqlite3,socket,subprocess
from pathlib import Path
from urllib.parse import urlsplit,unquote
from importlib.abc import MetaPathFinder
work=Path.cwd();private=Path(os.environ['TMPDIR']).resolve()
sys.path.insert(0,str(work));sys.path.insert(0,str(work/'tests'))
blocked=[]
class DenyEffects(MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'credentials','cle_active_profile','specialist_tools','app','learning_host','gemini_api','tool_ecosystem','external_providers','research_tools','python_lab','data_engine','semantic_memory','engineering_execution','wind_demo'}:
            blocked.append('import:'+fullname);raise ImportError('Forbidden effect module')
sys.meta_path.insert(0,DenyEffects())
def audit(event,args):
    denied=False
    if event=='sqlite3.connect':
        s=str(args[0]);p=unquote(urlsplit(s).path) if s.startswith('file:') else s
        denied=not Path(p).resolve().is_relative_to(private)
    elif event.startswith('socket.') or event in {'subprocess.Popen','os.system','os.exec','os.posix_spawn','os.fork','os.forkpty','ctypes.dlopen'}:
        denied=True
    elif event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
        p=Path(os.fsdecode(args[0])).absolute();flags=args[2] or 0
        if flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
            denied=not p.is_relative_to(private) and not (not Path(os.fsdecode(args[0])).is_absolute() and p.is_relative_to(work))
        elif any(x in {'credentials.py','.env','.aws','.ssh'} for x in p.parts):
            denied=True
    if denied:
        blocked.append(event);raise PermissionError('Forbidden real effect: '+event)
sys.addaudithook(audit)
import test_classic_artifact_provenance as test
entered=[]
def profile(frame,event,arg):
    if event=='call' and frame.f_code.co_filename==str(work/'tests/test_classic_artifact_provenance.py') and frame.f_code.co_name.startswith(('test_b','test_c','test_d','test_r','test_i')):
        entered.append(frame.f_code.co_name)
suite=unittest.defaultTestLoader.loadTestsFromModule(test)
print('PYTHON',sys.version.replace('\n',' '),flush=True)
print('COLLECTED',suite.countTestCases(),flush=True)
sys.setprofile(profile)
try:result=unittest.TextTestRunner(verbosity=2).run(suite)
finally:sys.setprofile(None)
print('METHODS',result.testsRun,'PASS',result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),'FAIL',len(result.failures),'ERROR',len(result.errors),'SKIP',len(result.skipped))
print('BODIES_ENTERED',len(entered),entered)
print('FORBIDDEN_AUDIT_ATTEMPTS',len(blocked),blocked)
sys.exit(0 if result.wasSuccessful() and len(entered)==49 and not blocked and not result.skipped else 1)
```

## Actual full campaign log

```text
PRE_SHA256
af121e0d778767d9f7a31f705ebc1bcd4f773dc309d655b4c6ed2e53573ac045  app.py
cbf98683b4e42e7fbf31fc6b6e3067a6a104c8e22ba8e1ac57fe3e369d6fb3d0  autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
c53b7cfb87acc014878c36116789b397f235c73cd9d369ca4239504c1f595956  engine.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  evidence_integrity.py
282a2ad1ab4c5a11e07e779572c3b533160431986271b43ad27e3771548e75b2  execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  experience_journal.py
383581317a35092e637cc3411d47fd892d96e4f78dcc3f9e13412e44500a8474  gemini_api.py
c985648abb719e7250ae603dd51b158c3604f95bb12c6eb4321759a67e1ff752  http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
1813436e12e79f14d3b37cda4658c8649aba076a12209f2c317aafaf5d6d27c3  runner.py
be4420d6975069ecd78e731c926e99ef411219dbc5bdab4d6a870c64e0d376d6  safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  secure_http.py
f0601b7992f8fc59732ab3a29663b6bffcd30a0bdbe72adaf86a5ad1aa8a6a6b  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
f554c26042e0804e5f6e0343a7c2e01eaaa2270012141aed01acd3166f880504  static/ui.js
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
5fd74b22af4bd3a873fdc6d81e3667095bf6c662a171d3897a31d7de3850f0b3  tests/test_artifact_provenance.py
2114438f3a5f42806bdd50c08d74c30fb3f76d4605b1c67ab619bf722255b584  tests/test_classic_artifact_provenance.py
e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e  tool_ecosystem.py
CAMPAIGN
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 49
test_b01_two_leaves_explicit_selected_not_last (test_classic_artifact_provenance.ClassicProvenance.test_b01_two_leaves_explicit_selected_not_last) ... ok
test_b02_unattributed_file_never_output (test_classic_artifact_provenance.ClassicProvenance.test_b02_unattributed_file_never_output) ... ok
test_b03_same_text_wrong_path_modified_or_replaced (test_classic_artifact_provenance.ClassicProvenance.test_b03_same_text_wrong_path_modified_or_replaced) ... ok
test_b04_mission_task_attempt_request_identity_swap (test_classic_artifact_provenance.ClassicProvenance.test_b04_mission_task_attempt_request_identity_swap) ... ok
test_b05_router_propagates_selected_actual_leaf (test_classic_artifact_provenance.ClassicProvenance.test_b05_router_propagates_selected_actual_leaf) ... ok
test_b06_failed_and_uncertain_diagnostic_only (test_classic_artifact_provenance.ClassicProvenance.test_b06_failed_and_uncertain_diagnostic_only) ... ok
test_b07_crash_before_task_selection (test_classic_artifact_provenance.ClassicProvenance.test_b07_crash_before_task_selection) ... ok
test_b08_selection_rollback_no_positive_checkpoint (test_classic_artifact_provenance.ClassicProvenance.test_b08_selection_rollback_no_positive_checkpoint) ... ok
test_b09_partial_ledger_restore_anchor_detected (test_classic_artifact_provenance.ClassicProvenance.test_b09_partial_ledger_restore_anchor_detected) ... ok
test_b10_two_parallel_tasks_callbacks_outside_db_lock (test_classic_artifact_provenance.ClassicProvenance.test_b10_two_parallel_tasks_callbacks_outside_db_lock) ... ok
test_b11_new_attempt_invalidates_restored_previous_selection (test_classic_artifact_provenance.ClassicProvenance.test_b11_new_attempt_invalidates_restored_previous_selection) ... ok
test_b12_native_uncaptured_and_untracked_leaf_hold (test_classic_artifact_provenance.ClassicProvenance.test_b12_native_uncaptured_and_untracked_leaf_hold) ... ok
test_b13_legacy_manual_dataset_not_output (test_classic_artifact_provenance.ClassicProvenance.test_b13_legacy_manual_dataset_not_output) ... ok
test_b14_qualified_dependencies_download_and_report_hold (test_classic_artifact_provenance.ClassicProvenance.test_b14_qualified_dependencies_download_and_report_hold) ... ok
test_b15_existing_autonomous_receipt_same_ledger_unchanged (test_classic_artifact_provenance.ClassicProvenance.test_b15_existing_autonomous_receipt_same_ledger_unchanged) ... ok
test_b16_selection_cannot_be_forged_in_checkpoint (test_classic_artifact_provenance.ClassicProvenance.test_b16_selection_cannot_be_forged_in_checkpoint) ... ok
test_b17_revise_without_selection_no_dependency_reopen_or_dispatch (test_classic_artifact_provenance.ClassicProvenance.test_b17_revise_without_selection_no_dependency_reopen_or_dispatch) ... ok
test_b18_raw_feedback_denied_before_reserve_then_distinct_qualified_text (test_classic_artifact_provenance.ClassicProvenance.test_b18_raw_feedback_denied_before_reserve_then_distinct_qualified_text) ... ok
test_c01_stale_checkpoint_before_first_new_dispatch (test_classic_artifact_provenance.ClassicProvenance.test_c01_stale_checkpoint_before_first_new_dispatch) ... ok
test_c02_upstream_reselected_same_text_after_context (test_classic_artifact_provenance.ClassicProvenance.test_c02_upstream_reselected_same_text_after_context) ... ok
test_c03_public_projection_no_internal_feedback_or_arbitrary_output (test_classic_artifact_provenance.ClassicProvenance.test_c03_public_projection_no_internal_feedback_or_arbitrary_output) ... ok
test_c04_fragment_request_and_current_source_checked_at_boundaries (test_classic_artifact_provenance.ClassicProvenance.test_c04_fragment_request_and_current_source_checked_at_boundaries) ... ok
test_c05_missing_duplicate_cycle_and_unbound_legacy_deny (test_classic_artifact_provenance.ClassicProvenance.test_c05_missing_duplicate_cycle_and_unbound_legacy_deny) ... ok
test_c06_multi_source_order_transitive_and_parallel (test_classic_artifact_provenance.ClassicProvenance.test_c06_multi_source_order_transitive_and_parallel) ... ok
test_d01_persisted_uncertain_blocks_transitive_consumption (test_classic_artifact_provenance.ClassicProvenance.test_d01_persisted_uncertain_blocks_transitive_consumption) ... ok
test_d02_callback_uncertain_never_qualifies (test_classic_artifact_provenance.ClassicProvenance.test_d02_callback_uncertain_never_qualifies) ... ok
test_d03_selection_checks_both_checkpoints_without_reexecution (test_classic_artifact_provenance.ClassicProvenance.test_d03_selection_checks_both_checkpoints_without_reexecution) ... ok
test_i01_submit_input_only (test_classic_artifact_provenance.ClassicProvenance.test_i01_submit_input_only) ... ok
test_i02_leaf_spoof_legacy (test_classic_artifact_provenance.ClassicProvenance.test_i02_leaf_spoof_legacy) ... ok
test_i03_drift (test_classic_artifact_provenance.ClassicProvenance.test_i03_drift) ... ok
test_i04_mission_attempt (test_classic_artifact_provenance.ClassicProvenance.test_i04_mission_attempt) ... ok
test_i05_fragment_receipt (test_classic_artifact_provenance.ClassicProvenance.test_i05_fragment_receipt) ... ok
test_i06_callback_drift (test_classic_artifact_provenance.ClassicProvenance.test_i06_callback_drift) ... ok
test_i07_public_download_ui (test_classic_artifact_provenance.ClassicProvenance.test_i07_public_download_ui) ... ok
test_i08_no_dispatch (test_classic_artifact_provenance.ClassicProvenance.test_i08_no_dispatch) ... ok
test_i09_mixed_report_hold (test_classic_artifact_provenance.ClassicProvenance.test_i09_mixed_report_hold) ... ok
test_i10_selection_both_checkpoints (test_classic_artifact_provenance.ClassicProvenance.test_i10_selection_both_checkpoints) ... ok
test_i11_input_publish_checkpoint_failure_orphan_refused (test_classic_artifact_provenance.ClassicProvenance.test_i11_input_publish_checkpoint_failure_orphan_refused) ... ok
test_i12_input_truncation_marker_bound_to_rendered_prompt (test_classic_artifact_provenance.ClassicProvenance.test_i12_input_truncation_marker_bound_to_rendered_prompt) ... ok
test_r01_all_selected_report_and_terminal_runner (test_classic_artifact_provenance.ClassicProvenance.test_r01_all_selected_report_and_terminal_runner) ... ok
test_r02_determinism_exact_bytes_and_provenance (test_classic_artifact_provenance.ClassicProvenance.test_r02_determinism_exact_bytes_and_provenance) ... ok
test_r03_stale_checkpoint_cannot_derive_or_read (test_classic_artifact_provenance.ClassicProvenance.test_r03_stale_checkpoint_cannot_derive_or_read) ... ok
test_r04_same_bytes_reselection_rejects_old_identity (test_classic_artifact_provenance.ClassicProvenance.test_r04_same_bytes_reselection_rejects_old_identity) ... ok
test_r05_changed_or_replaced_primary_refuses_report (test_classic_artifact_provenance.ClassicProvenance.test_r05_changed_or_replaced_primary_refuses_report) ... ok
test_r06_legacy_failed_uncertain_or_unselected_refuse (test_classic_artifact_provenance.ClassicProvenance.test_r06_legacy_failed_uncertain_or_unselected_refuse) ... ok
test_r07_graph_order_duplicate_cycle_and_report_cap (test_classic_artifact_provenance.ClassicProvenance.test_r07_graph_order_duplicate_cycle_and_report_cap) ... ok
test_r08_manual_and_dataset_not_derived_source (test_classic_artifact_provenance.ClassicProvenance.test_r08_manual_and_dataset_not_derived_source) ... ok
test_r09_list_detail_download_share_virtual_identity (test_classic_artifact_provenance.ClassicProvenance.test_r09_list_detail_download_share_virtual_identity) ... ok
test_r10_no_new_effect_receipt_or_report_file (test_classic_artifact_provenance.ClassicProvenance.test_r10_no_new_effect_receipt_or_report_file) ... METHODS 49 PASS 49 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 49 ['test_b01_two_leaves_explicit_selected_not_last', 'test_b02_unattributed_file_never_output', 'test_b03_same_text_wrong_path_modified_or_replaced', 'test_b04_mission_task_attempt_request_identity_swap', 'test_b05_router_propagates_selected_actual_leaf', 'test_b06_failed_and_uncertain_diagnostic_only', 'test_b07_crash_before_task_selection', 'test_b08_selection_rollback_no_positive_checkpoint', 'test_b09_partial_ledger_restore_anchor_detected', 'test_b10_two_parallel_tasks_callbacks_outside_db_lock', 'test_b11_new_attempt_invalidates_restored_previous_selection', 'test_b12_native_uncaptured_and_untracked_leaf_hold', 'test_b13_legacy_manual_dataset_not_output', 'test_b14_qualified_dependencies_download_and_report_hold', 'test_b15_existing_autonomous_receipt_same_ledger_unchanged', 'test_b16_selection_cannot_be_forged_in_checkpoint', 'test_b17_revise_without_selection_no_dependency_reopen_or_dispatch', 'test_b18_raw_feedback_denied_before_reserve_then_distinct_qualified_text', 'test_c01_stale_checkpoint_before_first_new_dispatch', 'test_c02_upstream_reselected_same_text_after_context', 'test_c03_public_projection_no_internal_feedback_or_arbitrary_output', 'test_c04_fragment_request_and_current_source_checked_at_boundaries', 'test_c05_missing_duplicate_cycle_and_unbound_legacy_deny', 'test_c06_multi_source_order_transitive_and_parallel', 'test_d01_persisted_uncertain_blocks_transitive_consumption', 'test_d02_callback_uncertain_never_qualifies', 'test_d03_selection_checks_both_checkpoints_without_reexecution', 'test_i01_submit_input_only', 'test_i02_leaf_spoof_legacy', 'test_i03_drift', 'test_i04_mission_attempt', 'test_i05_fragment_receipt', 'test_i06_callback_drift', 'test_i07_public_download_ui', 'test_i08_no_dispatch', 'test_i09_mixed_report_hold', 'test_i10_selection_both_checkpoints', 'test_i11_input_publish_checkpoint_failure_orphan_refused', 'test_i12_input_truncation_marker_bound_to_rendered_prompt', 'test_r01_all_selected_report_and_terminal_runner', 'test_r02_determinism_exact_bytes_and_provenance', 'test_r03_stale_checkpoint_cannot_derive_or_read', 'test_r04_same_bytes_reselection_rejects_old_identity', 'test_r05_changed_or_replaced_primary_refuses_report', 'test_r06_legacy_failed_uncertain_or_unselected_refuse', 'test_r07_graph_order_duplicate_cycle_and_report_cap', 'test_r08_manual_and_dataset_not_derived_source', 'test_r09_list_detail_download_share_virtual_identity', 'test_r10_no_new_effect_receipt_or_report_file']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
ok

----------------------------------------------------------------------
Ran 49 tests in 18.891s

OK
PYTHON_EXIT=0
JS_SYNTAX
JS_SYNTAX_EXIT=0
POST_SHA256
af121e0d778767d9f7a31f705ebc1bcd4f773dc309d655b4c6ed2e53573ac045  app.py
cbf98683b4e42e7fbf31fc6b6e3067a6a104c8e22ba8e1ac57fe3e369d6fb3d0  autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
c53b7cfb87acc014878c36116789b397f235c73cd9d369ca4239504c1f595956  engine.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  evidence_integrity.py
282a2ad1ab4c5a11e07e779572c3b533160431986271b43ad27e3771548e75b2  execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  experience_journal.py
383581317a35092e637cc3411d47fd892d96e4f78dcc3f9e13412e44500a8474  gemini_api.py
c985648abb719e7250ae603dd51b158c3604f95bb12c6eb4321759a67e1ff752  http_routes.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
1813436e12e79f14d3b37cda4658c8649aba076a12209f2c317aafaf5d6d27c3  runner.py
be4420d6975069ecd78e731c926e99ef411219dbc5bdab4d6a870c64e0d376d6  safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  secure_http.py
f0601b7992f8fc59732ab3a29663b6bffcd30a0bdbe72adaf86a5ad1aa8a6a6b  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
f554c26042e0804e5f6e0343a7c2e01eaaa2270012141aed01acd3166f880504  static/ui.js
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
5fd74b22af4bd3a873fdc6d81e3667095bf6c662a171d3897a31d7de3850f0b3  tests/test_artifact_provenance.py
2114438f3a5f42806bdd50c08d74c30fb3f76d4605b1c67ab619bf722255b584  tests/test_classic_artifact_provenance.py
e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e  tool_ecosystem.py
```
