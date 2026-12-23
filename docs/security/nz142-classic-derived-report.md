# NZ-142 — Classic deterministic derived report, H07-B R1

**GO_SYNTHETIC_CANDIDATE_SCOPED.** Exact parent ca2de5012f6fb980e7f243395b422adc8828d209, tree 171225768561a3eec7eb2daee80ea56700ce7eeb; branch candidate/nz142-classic-derived-report. New single offline Linux campaign: 37/37 PASS, B01–B18 + C01–C06 + D01–D03 unchanged (27/27), R01–R10 (10/10). All 37 bodies entered, 0 FAIL/ERROR/SKIP, 14.967s, exit 0. Zero forbidden audit attempts. All 25 pre/post hashes identical (24 staged Python files + temporary runner). No post-test code delta.

## Contract
- engine._derive_classic_report(m,base) reads the one current persisted mission under existing BEGIN IMMEDIATE and SecurityControl.in_transaction, compares full supplied checkpoint exactly, refuses stale caller, and uses shared cache, bounded 24-task topologically ordered plan, existing recursive _current_classic_snapshots + receipt/selection checks, 40 MiB aggregate snapshot budget (all captured files counted once), 8 MiB final report cap (safe.MAX_TEXT). All current declared mandatory tasks must be selected done and qualified. Root/source uncertainty, missing/duplicate/cycle/out-of-order dependencies, legacy, superseded/unselected receipts, changed path/size/hash/identity, observed anchor inconsistency or incompatible status/cap => HOLD. Nonlive/demo and manual/data/memory/lab tasks, declared dataset metadata or designated dataset directory/manual answer present => HOLD even if bytes are otherwise coherent. Existing raw metadata/history untouched. No new ledger, key, file, model, callback, or synthetic execution. Bounds apply to report; existing leaf behavior unchanged.
- Deterministic UTF-8 bytes: fixed version and explicit disclaimer; in persistent task order embed canonical JSON source metadata (task_id, attempt, execution_id, exact receipt SHA256, path, byte length, SHA256) and exact primary UTF-8 bytes, with counted delimiters. All side files verified through the receipt but not reproduced; export guard checks exact text unchanged, whole report checked without transformation. No mission goal is inserted or attributed. SHA256 of exact report; derivation identity canonical digest of version, mission ID, report digest, ordered source metadata. Exact virtual name derived-report/<mission>/<identity>.md. No report.md written or admitted. Different selected leaf (even same text) changes receipt and identity; old URL refuses, no generic path or ID fallback.
- read_result (exact virtual path, not task ID alias), read_artifact/download, artifacts/list and public_mission route all use same derivation helper. Detail returns artifact names and report metadata from same derivation/cache; app uses actual read_artifact directly rather than authorizing from earlier listing; existing authenticated parse_route and export/download guards unchanged. Ordinary qualified leaf reads remain separate, artifact_receipts intentionally leaf-only (virtual report not producer/dependency). If report incomplete, individual qualified leaf artifacts remain visible under existing rules; final_artifact None/aggregate HOLD, raw done projects interrupted. Runner when all tasks done checks persisted running checkpoint before setting done; if unavailable interrupted/HOLD. Revalidated at every report consumption; no stored final artifact or trusted aggregate claim. Raw aggregate status is not authority.
- **DERIVED_CONFIRMED means only reconstruction from currently selected results.** NZ134-F02 remains LOW OPEN: low-level empty-source root prompt digest cannot prove freshness or correspondence to a modified mission goal. Explicit ROOT_PROMPT_FRESHNESS_UNCONFIRMED in metadata and report. No scientific truth, independent review coverage, objective satisfaction or physical runtime guarantee. Current declared mandatory task set comes from existing persistent checkpoint; no separately anchored historical plan/never-dispatched task inventory exists, so cannot prove deleted never-executed tasks or coordinated checkpoint/ledger/host rollback. Existing anchor protects observed ledger inconsistencies, not all host rollback; old caller and superseded selected receipt refuse. Report snapshots are an observed host transaction, not physical filesystem fencing. A later change may invalidate link; download rechecks. No native, CLE, manual input, auto revision, H04–H06/H07-A changes or broad qualification.

## Preflight and test evidence
24 exact Git blobs from NZ136 (23 NZ139 set + http_routes.py for actual Handler parser in R09), recomputed Git blob SHA, static compile all and runner, 27 old bodies/test prefix byte-identical; exact original 13 inert effect-bearing stubs, real temp ledger/capture and H07-A fixture; existing router AST-exact and now actual do_GET AST (no app module import or listener); exact NZ139 runner guard with R profiler/count only added. Private Linux temp 0700, sanitized env, /usr/bin/python3 -I -S -B, mock providers only. No PC, WSL, M130, network, real credentials or DB, CI or native runtime. B14 old incomplete report HOLD oracle preserved unchanged. R01 actual terminal runner on all selected tasks; R02 deterministic exact bytes/hash/receipt; R03 stale caller; R04 identical text new attempt changes virtual ID; R05 content/identity drift; R06 failed/uncertain/legacy/unselected; R07 graph/cap; R08 dataset including unregistered designated directory/manual input; R09 real Handler GET AST + actual canonical parse of list/detail/encoded virtual download, stale URL 400; R10 zero reservation/finalize/provider/report write and unchanged execution rows/checkpoint/files. Learning OFF Restricted Free-only.

## Exact single campaign log including pre/post SHA256, all methods, exit

```text
=== PRE SHA256 ===
af121e0d778767d9f7a31f705ebc1bcd4f773dc309d655b4c6ed2e53573ac045  app.py
cbf98683b4e42e7fbf31fc6b6e3067a6a104c8e22ba8e1ac57fe3e369d6fb3d0  autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
9fd1483d1edafc798ae9d6896933b9c8a31ae73d09cb642691e147ba78d16215  engine.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  evidence_integrity.py
c4262d2f8f5c2a5095395c7f8aa42a0f3570a832e4c40804112062cbcc7a931a  execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  experience_journal.py
383581317a35092e637cc3411d47fd892d96e4f78dcc3f9e13412e44500a8474  gemini_api.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
be4420d6975069ecd78e731c926e99ef411219dbc5bdab4d6a870c64e0d376d6  safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  secure_http.py
f47e2b146d21694ef885eab2c6d43749d51740e0ca2a952f641d05c4d7190da3  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
5fd74b22af4bd3a873fdc6d81e3667095bf6c662a171d3897a31d7de3850f0b3  tests/test_artifact_provenance.py
1a48a3a88ff6518f3597235c829de7f467f3045612e71bea2acfa043c146bc4f  tests/test_classic_artifact_provenance.py
e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e  tool_ecosystem.py
c985648abb719e7250ae603dd51b158c3604f95bb12c6eb4321759a67e1ff752  http_routes.py
227fa68347306f8d4f5adb735f7a3979679944c55975e139a4fba1bab92aa08b  runner.py
=== SINGLE OFFLINE CAMPAIGN ===
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 37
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
test_r01_all_selected_report_and_terminal_runner (test_classic_artifact_provenance.ClassicProvenance.test_r01_all_selected_report_and_terminal_runner) ... ok
test_r02_determinism_exact_bytes_and_provenance (test_classic_artifact_provenance.ClassicProvenance.test_r02_determinism_exact_bytes_and_provenance) ... ok
test_r03_stale_checkpoint_cannot_derive_or_read (test_classic_artifact_provenance.ClassicProvenance.test_r03_stale_checkpoint_cannot_derive_or_read) ... ok
test_r04_same_bytes_reselection_rejects_old_identity (test_classic_artifact_provenance.ClassicProvenance.test_r04_same_bytes_reselection_rejects_old_identity) ... ok
test_r05_changed_or_replaced_primary_refuses_report (test_classic_artifact_provenance.ClassicProvenance.test_r05_changed_or_replaced_primary_refuses_report) ... ok
test_r06_legacy_failed_uncertain_or_unselected_refuse (test_classic_artifact_provenance.ClassicProvenance.test_r06_legacy_failed_uncertain_or_unselected_refuse) ... ok
test_r07_graph_order_duplicate_cycle_and_report_cap (test_classic_artifact_provenance.ClassicProvenance.test_r07_graph_order_duplicate_cycle_and_report_cap) ... ok
test_r08_manual_and_dataset_not_derived_source (test_classic_artifact_provenance.ClassicProvenance.test_r08_manual_and_dataset_not_derived_source) ... ok
test_r09_list_detail_download_share_virtual_identity (test_classic_artifact_provenance.ClassicProvenance.test_r09_list_detail_download_share_virtual_identity) ... ok
test_r10_no_new_effect_receipt_or_report_file (test_classic_artifact_provenance.ClassicProvenance.test_r10_no_new_effect_receipt_or_report_file) ... ok

----------------------------------------------------------------------
Ran 37 tests in 14.967s

OK
METHODS 37 PASS 37 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 37 ['test_b01_two_leaves_explicit_selected_not_last', 'test_b02_unattributed_file_never_output', 'test_b03_same_text_wrong_path_modified_or_replaced', 'test_b04_mission_task_attempt_request_identity_swap', 'test_b05_router_propagates_selected_actual_leaf', 'test_b06_failed_and_uncertain_diagnostic_only', 'test_b07_crash_before_task_selection', 'test_b08_selection_rollback_no_positive_checkpoint', 'test_b09_partial_ledger_restore_anchor_detected', 'test_b10_two_parallel_tasks_callbacks_outside_db_lock', 'test_b11_new_attempt_invalidates_restored_previous_selection', 'test_b12_native_uncaptured_and_untracked_leaf_hold', 'test_b13_legacy_manual_dataset_not_output', 'test_b14_qualified_dependencies_download_and_report_hold', 'test_b15_existing_autonomous_receipt_same_ledger_unchanged', 'test_b16_selection_cannot_be_forged_in_checkpoint', 'test_b17_revise_without_selection_no_dependency_reopen_or_dispatch', 'test_b18_raw_feedback_denied_before_reserve_then_distinct_qualified_text', 'test_c01_stale_checkpoint_before_first_new_dispatch', 'test_c02_upstream_reselected_same_text_after_context', 'test_c03_public_projection_no_internal_feedback_or_arbitrary_output', 'test_c04_fragment_request_and_current_source_checked_at_boundaries', 'test_c05_missing_duplicate_cycle_and_unbound_legacy_deny', 'test_c06_multi_source_order_transitive_and_parallel', 'test_d01_persisted_uncertain_blocks_transitive_consumption', 'test_d02_callback_uncertain_never_qualifies', 'test_d03_selection_checks_both_checkpoints_without_reexecution', 'test_r01_all_selected_report_and_terminal_runner', 'test_r02_determinism_exact_bytes_and_provenance', 'test_r03_stale_checkpoint_cannot_derive_or_read', 'test_r04_same_bytes_reselection_rejects_old_identity', 'test_r05_changed_or_replaced_primary_refuses_report', 'test_r06_legacy_failed_uncertain_or_unselected_refuse', 'test_r07_graph_order_duplicate_cycle_and_report_cap', 'test_r08_manual_and_dataset_not_derived_source', 'test_r09_list_detail_download_share_virtual_identity', 'test_r10_no_new_effect_receipt_or_report_file']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
CAMPAIGN_EXIT=0
=== POST SHA256 ===
af121e0d778767d9f7a31f705ebc1bcd4f773dc309d655b4c6ed2e53573ac045  app.py
cbf98683b4e42e7fbf31fc6b6e3067a6a104c8e22ba8e1ac57fe3e369d6fb3d0  autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
9fd1483d1edafc798ae9d6896933b9c8a31ae73d09cb642691e147ba78d16215  engine.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  evidence_integrity.py
c4262d2f8f5c2a5095395c7f8aa42a0f3570a832e4c40804112062cbcc7a931a  execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  experience_journal.py
383581317a35092e637cc3411d47fd892d96e4f78dcc3f9e13412e44500a8474  gemini_api.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
be4420d6975069ecd78e731c926e99ef411219dbc5bdab4d6a870c64e0d376d6  safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  secure_http.py
f47e2b146d21694ef885eab2c6d43749d51740e0ca2a952f641d05c4d7190da3  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
5fd74b22af4bd3a873fdc6d81e3667095bf6c662a171d3897a31d7de3850f0b3  tests/test_artifact_provenance.py
1a48a3a88ff6518f3597235c829de7f467f3045612e71bea2acfa043c146bc4f  tests/test_classic_artifact_provenance.py
e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e  tool_ecosystem.py
c985648abb719e7250ae603dd51b158c3604f95bb12c6eb4321759a67e1ff752  http_routes.py
227fa68347306f8d4f5adb735f7a3979679944c55975e139a4fba1bab92aa08b  runner.py
```

## Temporary runner (not committed)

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
    if event=='call' and frame.f_code.co_filename==str(work/'tests/test_classic_artifact_provenance.py') and frame.f_code.co_name.startswith(('test_b','test_c','test_d','test_r')):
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
sys.exit(0 if result.wasSuccessful() and len(entered)==37 and not blocked and not result.skipped else 1)
```

## Scope
Only engine.py, app.py detail/download transport, tests/test_classic_artifact_provenance.py, this document. No ledger/authority/router/schema modifications, no main/merge/deployment. Candidate only, [skip ci]. Readback of all changed paths, parent, branch and full tree diff verified in delivery message.
