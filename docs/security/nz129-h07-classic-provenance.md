# NZ-129 — H07-B classic provenance candidate

**Disposition: HOLD_FINAL_STATIC_DELTA / PARTIAL_CLASSIC_PROVENANCE.** Single campaign on the tested implementation: B01–B16 16/16 PASS. A subsequent static-only conservative safety delta in engine.py disables the old automatic revision / raw feedback path; no retry or further test campaign authorized. Final published engine.py is **not the byte sequence of the campaign**. Do not treat 16/16 as qualification of the final commit. Other tested source bytes unchanged.

Exact parent NZ124 `0bba5fcee738a84f99423d4cb1a1f43db72e46cd`, tree `e3d9a968527fae75d09c05b66f1e2c31d9bd72b3`; branch candidate/nz129-h07-classic-provenance. NZ126 integrated H08 is deliberately not the base. Scope only security_control.py, safe_artifacts.py, execution_authority.py, engine.py, gemini_api.py, tool_ecosystem.py, app.py (strictly public classic projection), new focused test and this report.

## Implemented trust boundary

- Classic result_binding in the existing anchored executions table is additive only when the old anchor has validated; separate strict classic_v1 pending/terminal format (mission 12-hex, task, 32-hex attempt/execution, task projection SHA256, exact request binding, route/kind, terminal state, role, file manifest, exact text digest, selection/superseded markers). No new registry, key, security_state or autonomous/CLE changes. The autonomous result_receipt parser does not accept classic_v1 and vice versa. Actual coexistence B15 on one ledger.
- Persist task attempt before leaf admission, validate current running task and scope against actual mission/ledger, reserve/dispatch and pending binding in same transaction. The leaf callback runs outside any SQLite transaction/LAUNCH_GATE. A separate exclusive directory classic-results/<task>/<attempt>/<execution> is created, live safe writer capture with identity/dev/ino, bounds and allowlist. Text is materialized by trusted code **inside that leaf, before finalization** to exact result.md UTF-8 bytes; no post-terminal arbitrary task-wide file attribution. Research sources.json and ISA wind.csv/parameters.json supported only as actual captured safe writes of the same leaf. Unknown entries, non-text aggregate, outside capture, replaced object, untracked direct writer or failed verification deny positive evidence. Single file <= existing writer/reader bounds, 40 files/40 MiB overall. Terminal finalize + receipt sealed atomically; failed/uncertain rows diagnostic-only if exact captured entries, otherwise unconfirmed pending receipt with denial. No claim of OS physical cleanup for native or untracked routes.
- ClassicLeaf returned explicitly through classic_model/classic_tool and both routed adapters; planning existing no-task call remains unchanged and cannot confer output provenance. No chronological inference or task-wide authorization. Engine save(selected=leaf) checks prior persisted running attempt, exact task digest, receipt and same snapshot text then marks that leaf selected atomically with task checkpoint. At most one selected per attempt. No checkpoint-only claim can select an alternative. On later attempt dispatch previous receipts superseded in the same anchor transaction; old selected checkpoint recovery does not qualify after supersession. Unresolved old started/uncertain/unselected-success attempt refuses subsequent admission; recovery conservatively flags running task uncertainty, and selection failure raises HOLD. No automatic replay. Before a new attempt's first dispatch, no independent anchor yet attests raw allocation; old receipt remains historical, not current output for new attempt. Full coordinated host/DB rollback remains outside existing anchor guarantee.
- read_result, lab_inputs dependency bytes, artifacts, read_artifact and public_mission verify selected receipt, complete file identity/path/size/hash, exact primary and folder, same byte snapshot. Raw done and coherent checksum-only legacy never qualify; input dataset/mission/manual text are not output artifacts. Raw internal get/all_missions preserved. Public list/detail/action responses projected via app; raw event text withheld as historical. Review declaration parsed from qualified selected output; no H08/independent scientific claim. 
- Native/lab/data/memory/demo aggregate execution outputs and synthesized mission report remain explicitly HOLD (engine refuses those task paths before effect; direct lab helper also refuses). Existing operator dataset upload remains metadata input; copies cannot turn into qualified outputs. Manual answer retained as input with no automatic resume or positive output. Legacy results stay stored and are UNCONFIRMED; no retro-validation. Application may display interrupted despite all task outputs verified because aggregate report has no qualified producer. No deploy. This is intentionally a fail-closed subset, not a fully functioning classic mission workflow.

## Final static-only safety delta (after the one campaign)

Review of the tested execution runner identified a residual reachable old branch: on a revise exception from check_review, t.review (not yet a selected task result) could cause automatic revision of dependencies, and prior raw feedback could be sent in a later prompt. That path is not a qualified H07-B consumer. To avoid leaving a compatibility bypass, final engine.py replaces automatic dependency revision with a HOLD event and refuses raw feedback before any effect. It does not erase the historic feedback or journal. No second campaign; this exact final change remains NOT_RUN and must be independently tested.

- Tested engine.py SHA256: `9f6b57efc7d6dbecc713638d0a2b0838debcc3fb8812ebd6b60220bce263f839`
- Final engine.py SHA256 (static compile/readback target): `a0d7406a8eec728a23479178f215004e45659596eba96cfbcad8bc4c2f68979c`
- All other candidate source bytes equal the campaign. Final engine static AST compilation PASS, no product imports/second test run. H07-B candidate remains HOLD for final qualification, review-driven revision, native/aggregate routes, production UI and physical runtime.

## Preflight and test oracles

Verified original bytes against exact parent Git blobs and SHA-256, examined static and dynamic import closure, AST compiled all edited sources and 16 discovered test methods. 22 original Python files staged plus new test = 23. Secure HTTP exact blob e513ae7986e8f0adc8d3e46061eb5426d6d1daba. Engine actual module imported under 13 inert effect-bearing stubs: gemini_api, research_tools, quotas, python_lab, external_providers, tool_ecosystem, data_engine, semantic_memory, export_guard, engineering_execution, intelligence_lab, benchmark_policy, capacity. Actual router routed functions AST-extracted from exact candidate source; provider callback mocked, not actual module import or credential restore. app static compile and routes inspected only (no server). H07-A exact NZ124 test helper used for B15 same-DB coexistence, full historical H07-A/H01–H06 suites not rerun. No claim of full regression coverage. Runner audit denied SQLite outside temp, network/socket/DNS/subprocess/native library loads and forbidden actual imports; instrumentation, not OS sandbox proof.

- B01 explicit selection among two succeeded leaves, older selected rather than latest.
- B02 actual captured side files, untracked arbitrary files denied; B03 exact UTF8, altered bytes and same-byte inode replacement denied.
- B04 mission/task/attempt/argument association refused; B05 both actual router functions propagate selected leaf, no unapproved route.
- B06 failed/uncertain diagnostic-only and no next leaf; B07 crash before selection recovery HOLD; B08 selected receipt/checkpoint rollback; B09 partial ledger restore anchor refusal.
- B10 parallel distinct tasks with bounded callback barrier outside DB lock; B11 new attempt supersedes restored prior selection; B12 native refused, unknown direct writes no positive output.
- B13 coherent legacy, operator dataset input only and actual manual submission not output; B14 dependency/download and aggregate report HOLD; B15 exact autonomous receipt same ledger retained; B16 coherent alternative leaf pointer forged in checkpoint refused.
- Focused synthetic tests do not establish full live provider routes, Windows file identities, report composition, actual physical cleanup, operator identity or complete classic workflow. No provider, real credentials or DB, PC/WSL, CI, M130, main, merge/deploy. Learning OFF Restricted Free-only.

Original staged blobs:
- `app.py`: `adbf44d7583a44b58f54126aae01ee9574e45fa8`
- `autonomous_engine.py`: `4b7a86ff6706eb65230a429950226219ec149eb5`
- `autonomous_tools.py`: `3f429ebecff0c886fe24a0c082cd55c9335954b1`
- `cle_budget.py`: `a4eb9e978ed63dc391dc66520b90b484804f9a18`
- `engine.py`: `6cdc90878f1d8de731f44bf0bba7932e9365e8f5`
- `engineering_specs.py`: `83976472131ceb08b46e7edd5cf287edd2391e6b`
- `evidence_integrity.py`: `961c675c3d18b029feb94ac84179d6f6a8b6caf0`
- `execution_authority.py`: `33694ac62f934ff49f947854dbf42d8c9f83035f`
- `experience_errors.py`: `eabdba12f90d5823392188de59e35f8ae6a48da5`
- `experience_journal.py`: `43cc47b7922d65d7b5b3582b5ed3440cce0f7055`
- `gemini_api.py`: `a0d0df0356e026d904413a90b65f461fcfcc5895`
- `identity.py`: `e0293de7b9f44ac65fd6b5ebb2701997e57a60b6`
- `profile_guard.py`: `4d9a34580383ef264a0a79c5c3efda6d6474be8b`
- `restricted_policy.py`: `f4ed54456b37e55617612e89a9b03c0a4590f230`
- `safe_artifacts.py`: `b472cd587832dacfbdb4f00eebc3454a144fb41b`
- `secure_http.py`: `e513ae7986e8f0adc8d3e46061eb5426d6d1daba`
- `security_control.py`: `4a771fa97ac09c55821747bbb8e1cfafb83e61d5`
- `security_state.py`: `ce11e0755341166730ad4385883d8051106b92c4`
- `stop_signal.py`: `00a61daab3bd85dfe53572ec146e9d4b692fec0d`
- `storage_paths.py`: `2a74a54b2cd6e0c559ae2f75166f3c374b893f3f`
- `tests/test_artifact_provenance.py`: `e7c6deb7a63ee9d1c76ed168996ca1bd152245c6`
- `tool_ecosystem.py`: `de72f7159548342d8477296e33033b6f1826e4e6`

## One isolated cloud campaign

Linux Python -I -S -B, env cleared except PATH/locale/private HOME/TMPDIR/restricted policy. Temporary SQLite and output workspace, no real provider or subprocess. Temporary runner below (not committed):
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
sys.exit(0 if result.wasSuccessful() and len(entered)==16 and not blocked and not result.skipped else 1)
```

Actual complete campaign log including hashes before and after the test:
```text
PRE_SHA256
0dafba2df61a4d542ff28d528f9bf77c40264a30f615bfd5c58a6322bd9d5445  app.py
cbf98683b4e42e7fbf31fc6b6e3067a6a104c8e22ba8e1ac57fe3e369d6fb3d0  autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
9f6b57efc7d6dbecc713638d0a2b0838debcc3fb8812ebd6b60220bce263f839  engine.py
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
1d4406802e6fb22981256d4cc2b4f61fc46c9dbb367c1fef23494e2bce81c1d5  tests/test_classic_artifact_provenance.py
ac7dc0ed2b3d01c7b5288848b4a19221a040543a5e31d9aa4fe387dbce7372eb  tool_ecosystem.py
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 16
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

----------------------------------------------------------------------
Ran 16 tests in 3.132s

OK
METHODS 16 PASS 16 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 16 ['test_b01_two_leaves_explicit_selected_not_last', 'test_b02_unattributed_file_never_output', 'test_b03_same_text_wrong_path_modified_or_replaced', 'test_b04_mission_task_attempt_request_identity_swap', 'test_b05_router_propagates_selected_actual_leaf', 'test_b06_failed_and_uncertain_diagnostic_only', 'test_b07_crash_before_task_selection', 'test_b08_selection_rollback_no_positive_checkpoint', 'test_b09_partial_ledger_restore_anchor_detected', 'test_b10_two_parallel_tasks_callbacks_outside_db_lock', 'test_b11_new_attempt_invalidates_restored_previous_selection', 'test_b12_native_uncaptured_and_untracked_leaf_hold', 'test_b13_legacy_manual_dataset_not_output', 'test_b14_qualified_dependencies_download_and_report_hold', 'test_b15_existing_autonomous_receipt_same_ledger_unchanged', 'test_b16_selection_cannot_be_forged_in_checkpoint']
FORBIDDEN_AUDIT_ATTEMPTS 0 []

EXIT=0
POST_SHA256
0dafba2df61a4d542ff28d528f9bf77c40264a30f615bfd5c58a6322bd9d5445  app.py
cbf98683b4e42e7fbf31fc6b6e3067a6a104c8e22ba8e1ac57fe3e369d6fb3d0  autonomous_engine.py
5877e5eea997ba3bb168b81b97a257e9df9a1f3422c2045a26649f26b33cc66f  autonomous_tools.py
cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2  cle_budget.py
9f6b57efc7d6dbecc713638d0a2b0838debcc3fb8812ebd6b60220bce263f839  engine.py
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
1d4406802e6fb22981256d4cc2b4f61fc46c9dbb367c1fef23494e2bce81c1d5  tests/test_classic_artifact_provenance.py
ac7dc0ed2b3d01c7b5288848b4a19221a040543a5e31d9aa4fe387dbce7372eb  tool_ecosystem.py
```

16 actual bodies, 16 PASS, 0 FAIL/ERROR/SKIP, exit 0. 23 pre/post test-time hashes identical, zero forbidden audit attempts. Final post-campaign safety-only engine delta documented above, final exact candidate **HOLD**, no retry.
