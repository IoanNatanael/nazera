# NZ-132 — Classic current dependency receipts (NZ131-F01/F02/F03)

**GO_SYNTHETIC_CANDIDATE_SCOPED.** Exact parent 9c8412b098dcc4f42cbcb8e3a4ce5e7bc7df6bfe, tree ffb08c334d74aa6725cce1d76ff40de8d4fb349f; branch candidate/nz132-classic-current-dependencies. One offline Linux synthetic campaign: 24/24 PASS, 24 entered, 0 FAIL/ERROR/SKIP, 6.639s, exit 0. No forbidden audit attempts. No post-test source delta. 24 pre/post hashes identical (23 staged Python files plus temporary runner).

## Controls
- F01: engine._task_snapshots reloads the persistent mission and exact current task/attempt/execution/artifact/status+task digest inside an explicit BEGIN IMMEDIATE with SecurityControl.in_transaction, using the existing recovery anchor. Old selected receipt is not enough before supersession. Preparation compares caller direct dependencies against current records, then binds current selected snapshots. Admission recomputes before reserve/dispatch in that same transaction; separate last pre-callback check, then terminal and selection checks. Selection checks both persisted current upstream closure and proposed checkpoint before receipt selection/checkpoint commit, no nested connection inside ledger transaction. No transaction spans external callback. Logical admission/selection atomicity only; no physical fencing after the last check or protection against coordinated host rollback. If dependency drifts during callback, result cannot qualify at terminal or selection.
- F02: classic_v1 now requires source_binding in pending+terminal receipt. Existing execution request binding and exact prompt SHA256 coexist in the same anchored receipt. Direct sources ordered as task.deps; each includes task/attempt/execution, path, digest of exact selected upstream receipt, full byte size/SHA256, prefix fragment char and UTF-8 byte length/SHA256, exact rendered segment SHA256 (prefix offset zero, includes ID and truncation marker). Same checked bytes generate prompt and witness; export transform differing from verified full bytes refused. Actual request prompt SHA256 must match reconstructed prompt for bound routes; no dependency leaf has explicit empty witness even for trusted low-level calls. Missing witness on old receipts denies qualification, no retrovalidation. Recursive exact upstream closure through receipts with cycle/duplicate/missing denial, 24-task and 40 MiB snapshot aggregate cap; cache scoped to one transaction. Nontext research/ISA with dependencies fail closed, no admission of unconsumed source context. Request digest and witness not independent authority. Source checks also at read_result, artifact/download, lab_inputs and public qualified task projection through common _task_snapshots.
- F03: public_mission uses explicit mission/task configuration allowlists, removes raw feedback, attempt/digest/execution/internal and unknown fields. Actual result fields only from verified receipt and snapshots. Raw journal and operator inputs remain stored; public generic HISTORICAL_UNCONFIRMED and OPERATOR_INPUT_UNCONFIRMED markers; dataset names as inputs, not digests. UI live not tested, each public task snapshot is individually verified (not a globally atomic UI snapshot).
- No schema/registry/anchor change, no changed caps or H07-A/autonomous/H04–H06 implementation. Existing no-task planning interface remains unchanged; routers only propagate binding. Native, aggregate, manual input/preview (not a qualified output), automatic revision, memory/data/demo and CLE remain distinct HOLD; no attempt to qualify or restore them. No claim of physical effect atomicity or coordinated rollback resistance, no deployment.

## Tests and preflight
23 original Git blobs from exact NZ130 independently computed Git framing, including secure_http.py e513ae7986e8f0adc8d3e46061eb5426d6d1daba. Compile all candidate Python files and runner; checked import/call closure, exact NZ130 13 inert stubs and H07-A helper with real ledger/captures, router functions AST-exact, limits 24 tasks and fixture budget 20, no product imports with live providers. B01–B18 original test file prefix and AST bodies identical, no fixture adaptation. C01 stale old selection before new dispatch, C02 same bytes/new upstream selection after context, C03 no public internal/raw arbitrary fields, C04 fragment/request tamper, missing binding and source change before selection, C05 missing/duplicate/self-cycle and legacy no binding in anchored temp fixture, C06 multi-source exact opposite orders, concurrent callbacks, transitive invalidation. B15 existing real autonomous receipt on same ledger preserves separation. H04–H06 historical suites not rerun. No PC/WSL/CI/provider/credential/real DB/native/M130/main/merge/deploy.
Single run with existing NZ130 isolated runner count adjusted to 24 and profile B/C methods. Linux /usr/bin/python3 -I -S -B, env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME/TMPDIR private, NAZERA_SESSION_POLICY restricted. Learning OFF Restricted Free-only.

## Exact campaign log (including pre/post SHA256, all methods and exit)
```text
=== PRE SHA256 ===
0dafba2df61a4d542ff28d528f9bf77c40264a30f615bfd5c58a6322bd9d5445  app.py
cbf98683b4e42e7fbf31fc6b6e3067a6a104c8e22ba8e1ac57fe3e369d6fb3d0  autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
e89c20bbc3322149045da027e412dc466a76b28772cb5efcab8aa6d92fc72ffd  engine.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  evidence_integrity.py
0e579f116de7f59c5cb2cecade9a079c40a4bfa62285a860dfdd106762dd8eda  execution_authority.py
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
961832d4d1fe7c8467f0431dbe6241df2fb7b2834fd019560b0dcb5219c29908  tests/test_classic_artifact_provenance.py
e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e  tool_ecosystem.py
f4774ada1077b6dfdd04580e83af44721ad98fa9919c722f562f070792bb6b3d  runner.py
=== SINGLE OFFLINE CAMPAIGN ===
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 24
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

----------------------------------------------------------------------
Ran 24 tests in 6.639s

OK
METHODS 24 PASS 24 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 24 ['test_b01_two_leaves_explicit_selected_not_last', 'test_b02_unattributed_file_never_output', 'test_b03_same_text_wrong_path_modified_or_replaced', 'test_b04_mission_task_attempt_request_identity_swap', 'test_b05_router_propagates_selected_actual_leaf', 'test_b06_failed_and_uncertain_diagnostic_only', 'test_b07_crash_before_task_selection', 'test_b08_selection_rollback_no_positive_checkpoint', 'test_b09_partial_ledger_restore_anchor_detected', 'test_b10_two_parallel_tasks_callbacks_outside_db_lock', 'test_b11_new_attempt_invalidates_restored_previous_selection', 'test_b12_native_uncaptured_and_untracked_leaf_hold', 'test_b13_legacy_manual_dataset_not_output', 'test_b14_qualified_dependencies_download_and_report_hold', 'test_b15_existing_autonomous_receipt_same_ledger_unchanged', 'test_b16_selection_cannot_be_forged_in_checkpoint', 'test_b17_revise_without_selection_no_dependency_reopen_or_dispatch', 'test_b18_raw_feedback_denied_before_reserve_then_distinct_qualified_text', 'test_c01_stale_checkpoint_before_first_new_dispatch', 'test_c02_upstream_reselected_same_text_after_context', 'test_c03_public_projection_no_internal_feedback_or_arbitrary_output', 'test_c04_fragment_request_and_current_source_checked_at_boundaries', 'test_c05_missing_duplicate_cycle_and_unbound_legacy_deny', 'test_c06_multi_source_order_transitive_and_parallel']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
CAMPAIGN_EXIT=0
=== POST SHA256 ===
0dafba2df61a4d542ff28d528f9bf77c40264a30f615bfd5c58a6322bd9d5445  app.py
cbf98683b4e42e7fbf31fc6b6e3067a6a104c8e22ba8e1ac57fe3e369d6fb3d0  autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
e89c20bbc3322149045da027e412dc466a76b28772cb5efcab8aa6d92fc72ffd  engine.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  evidence_integrity.py
0e579f116de7f59c5cb2cecade9a079c40a4bfa62285a860dfdd106762dd8eda  execution_authority.py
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
961832d4d1fe7c8467f0431dbe6241df2fb7b2834fd019560b0dcb5219c29908  tests/test_classic_artifact_provenance.py
e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e  tool_ecosystem.py
f4774ada1077b6dfdd04580e83af44721ad98fa9919c722f562f070792bb6b3d  runner.py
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
    if event=='call' and frame.f_code.co_filename==str(work/'tests/test_classic_artifact_provenance.py') and frame.f_code.co_name.startswith(('test_b','test_c')):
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
sys.exit(0 if result.wasSuccessful() and len(entered)==24 and not blocked and not result.skipped else 1)
```

## Scope
Only engine.py, execution_authority.py, security_control.py, gemini_api.py, tool_ecosystem.py, tests/test_classic_artifact_provenance.py, this document. Readback complete tree diff and exact files verified in delivery message. Candidate-only; [skip ci].
