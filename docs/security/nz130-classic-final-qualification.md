# NZ-130 — Exact final classic provenance synthetic qualification

**Disposition: GO_SYNTHETIC_QUALIFICATION — scoped H07-B candidate only.** New single independent campaign on final NZ129 product bytes: 18/18 PASS (16 unchanged B01–B16 + B17/B18), 18 bodies entered, 0 FAIL/ERROR/SKIP, 3.812s, exit 0. No forbidden audit attempts. No retry, no product modification. The earlier NZ129 campaign on the different engine hash is not retroactively qualified.

- Exact parent: `f2fa97c59591ff7ba03136fbf2706da2184fa172`, tree `8715881aa7294f76e9d8083222c5cfb347b91387`. Branch `candidate/nz130-classic-final-qualification`; only `tests/test_classic_artifact_provenance.py` and this report changed.
- Final engine SHA256 `a0d7406a8eec728a23479178f215004e45659596eba96cfbcad8bc4c2f68979c` (blob d0735b6883babdbb5e8df5f08cecc2e95e7e5bca), not prior 9f6b57... . All 23 original Python blobs independently computed using Git blob framing and matched exact commit, including secure_http.py e513ae7986e8f0adc8d3e46061eb5426d6d1daba. No main retrieval. Original B01–B16 byte prefix unchanged; AST comparison confirms all 16 method bodies/asertions identical; new test SHA256 8f004b281d346c7cb1c680ba5f383ec3377744f03aef99fc5a1fef13ada23434.
- Preflight AST/compile all 23 Python files plus documented runner; imports reviewed including dynamically imported engine, autonomous modules and H07-A fixture; existing 13 inert effect-bearing stubs installed before imports, app only staged/static, actual Gemini/tool router function AST extracted without importing effectful modules. Reviewed actual claim/release, no grant expansion, task/attempt digest, 2-worker pool and slot/caps (20 fixture calls, 24 autonomous fixture tool limit). Real local ledger and workspace private temporary; no real providers, credentials, DNS/sockets, subprocess, product DB/PC. Existing NZ129 runner preserved except expected 18 entered. Linux /usr/bin/python3 -I -S -B, sanitized environment HOME/TMPDIR private, PATH /usr/bin:/bin, LC_ALL C.UTF-8, NAZERA_SESSION_POLICY restricted. 24 pre/post hashes equal (23 Python files + temporary runner).
- B17: selected dependency a; real start(retry=True) explicitly invoked once to test ready review b; capture only outer scheduling thread then invoke actual runner with real thread pool. Real routed delegate leaf (mock provider response) returns REVISE, actual check_review raises; b failed, successful leaf unselected, raw review and HOLD event retained, public review/output not positive. Dependent c remains pending; a exact prior checkpoint and receipt unchanged; exactly one new execution (review), no re-open or redispatch a/c, no automatic restart; ACTIVE and activity released. Existing qualified dependency read still positive.
- B18: existing persisted raw feedback causes classic_review_feedback_hold before provider/router/leaf invocation or reservation. Assert actual ledger rows/checkpoint unchanged, no prompt.txt, no positive b output and original raw feedback retained. Distinct clean task c explicitly persisted (not retry of b), uses exact router with mock provider once and actual capture/selected receipt, exact UTF-8 output and verified dependency; no raw feedback in prompt, one new execution only.
- B01–B16 all PASS on final product bytes, including B15 same-ledger actual H07-A receipt. No new H04–H06/H08 independent qualification, full app/server/UI or live provider/physical concerns not tested. Native/aggregate/manual input/revision/CLE/H08 coverage remain distinct HOLD; no automatic revision or recovery claim. Learning OFF, Restricted, Free-only.

## Exact campaign output (pre/post SHA256, whole test log, exit)

```text
=== PRE SHA256 ===
0dafba2df61a4d542ff28d528f9bf77c40264a30f615bfd5c58a6322bd9d5445  app.py
cbf98683b4e42e7fbf31fc6b6e3067a6a104c8e22ba8e1ac57fe3e369d6fb3d0  autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
a0d7406a8eec728a23479178f215004e45659596eba96cfbcad8bc4c2f68979c  engine.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  evidence_integrity.py
d336ad9147ce70bcf524c7315981fa57361aa210460746d84ae7155c1af71573  execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  experience_journal.py
671af8f18eea027d884a6513fda3c7b80946eb70df6084466cd178815a346b55  gemini_api.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
be4420d6975069ecd78e731c926e99ef411219dbc5bdab4d6a870c64e0d376d6  safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  secure_http.py
ad23b726c92078150c5b9fc5e59219c5180b4053721c0e155125fcaf2619534e  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
5fd74b22af4bd3a873fdc6d81e3667095bf6c662a171d3897a31d7de3850f0b3  tests/test_artifact_provenance.py
8f004b281d346c7cb1c680ba5f383ec3377744f03aef99fc5a1fef13ada23434  tests/test_classic_artifact_provenance.py
ac7dc0ed2b3d01c7b5288848b4a19221a040543a5e31d9aa4fe387dbce7372eb  tool_ecosystem.py
1e77ab35f3bfc659d1b821b61439ba8e474a13f7174749815604b51ab19b3896  runner.py
=== SINGLE OFFLINE CAMPAIGN ===
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 18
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

----------------------------------------------------------------------
Ran 18 tests in 3.812s

OK
METHODS 18 PASS 18 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 18 ['test_b01_two_leaves_explicit_selected_not_last', 'test_b02_unattributed_file_never_output', 'test_b03_same_text_wrong_path_modified_or_replaced', 'test_b04_mission_task_attempt_request_identity_swap', 'test_b05_router_propagates_selected_actual_leaf', 'test_b06_failed_and_uncertain_diagnostic_only', 'test_b07_crash_before_task_selection', 'test_b08_selection_rollback_no_positive_checkpoint', 'test_b09_partial_ledger_restore_anchor_detected', 'test_b10_two_parallel_tasks_callbacks_outside_db_lock', 'test_b11_new_attempt_invalidates_restored_previous_selection', 'test_b12_native_uncaptured_and_untracked_leaf_hold', 'test_b13_legacy_manual_dataset_not_output', 'test_b14_qualified_dependencies_download_and_report_hold', 'test_b15_existing_autonomous_receipt_same_ledger_unchanged', 'test_b16_selection_cannot_be_forged_in_checkpoint', 'test_b17_revise_without_selection_no_dependency_reopen_or_dispatch', 'test_b18_raw_feedback_denied_before_reserve_then_distinct_qualified_text']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
CAMPAIGN_EXIT=0
=== POST SHA256 ===
0dafba2df61a4d542ff28d528f9bf77c40264a30f615bfd5c58a6322bd9d5445  app.py
cbf98683b4e42e7fbf31fc6b6e3067a6a104c8e22ba8e1ac57fe3e369d6fb3d0  autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
a0d7406a8eec728a23479178f215004e45659596eba96cfbcad8bc4c2f68979c  engine.py
091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a  engineering_specs.py
d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb  evidence_integrity.py
d336ad9147ce70bcf524c7315981fa57361aa210460746d84ae7155c1af71573  execution_authority.py
6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b  experience_errors.py
e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40  experience_journal.py
671af8f18eea027d884a6513fda3c7b80946eb70df6084466cd178815a346b55  gemini_api.py
bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46  identity.py
c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e  profile_guard.py
95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3  restricted_policy.py
be4420d6975069ecd78e731c926e99ef411219dbc5bdab4d6a870c64e0d376d6  safe_artifacts.py
f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608  secure_http.py
ad23b726c92078150c5b9fc5e59219c5180b4053721c0e155125fcaf2619534e  security_control.py
8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c  security_state.py
e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b  stop_signal.py
b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741  storage_paths.py
5fd74b22af4bd3a873fdc6d81e3667095bf6c662a171d3897a31d7de3850f0b3  tests/test_artifact_provenance.py
8f004b281d346c7cb1c680ba5f383ec3377744f03aef99fc5a1fef13ada23434  tests/test_classic_artifact_provenance.py
ac7dc0ed2b3d01c7b5288848b4a19221a040543a5e31d9aa4fe387dbce7372eb  tool_ecosystem.py
1e77ab35f3bfc659d1b821b61439ba8e474a13f7174749815604b51ab19b3896  runner.py
```

## Temporary runner (not committed; exact prior runner except expected count)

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
    if event=='call' and frame.f_code.co_filename==str(work/'tests/test_classic_artifact_provenance.py') and frame.f_code.co_name.startswith('test_b'):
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
sys.exit(0 if result.wasSuccessful() and len(entered)==18 and not blocked and not result.skipped else 1)
```

## Candidate diff contract

One sole parent equal to final NZ129; append two focused tests with helpers to the original test file and add this standalone report. No changes to product sources, policy, historical report, DB migration or other tests. No CI requested; [skip ci]. Readback performed by WORKER DOT after GitHub publication; branch/ref/commit and complete tree diff validated separately in delivery message.
