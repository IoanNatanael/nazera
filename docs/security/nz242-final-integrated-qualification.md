# NZ-242 — final exact-source guarded integrated synthetic qualification

**GO_FINAL_INTEGRATED_SYNTHETIC_SCOPED.** Exact product base NZ220 30a455d788d1969a76d3070bb9b7006865e767df, tree 75ab437252c100ece4cb6a67fc48b1884292af85. Candidate candidate/nz242-final-integrated-qualification. NZ221 independent static scoped acceptance per mandate, no claim of native or physical qualification. No product file changed; new test fixture and this evidence report only. H03-F01/R3-B/native/physical/bounded STOP persistence stay HOLD. Learning OFF Restricted Free-only.

## Scope and preselected oracles

Verified 44 exact NZ220 staged Git blobs (manifest below), source/test dependencies from the prior INT/NZ220 campaigns. All named source bytes unchanged throughout. Used original NZ214 harness tests/nz214_int_campaign.py SHA256 4aac65a195a5a57b574ae0ca30bf85570efaf66587efe6857cf485438a8eb503, **unmodified** for all seven Python INT oracles. Original Node INT02 VM body and preload exact. Separate targeted selector/profile/count adaptation of the same original guard, reproduced below; no guard exemptions or assertion weakening.

Historical tests inspected for caller coverage: test_engine includes unrelated demo/simulator/legacy paths; test_http constructs live servers/sockets; test_storage_paths includes credential/profile/subprocess tests; test_execution_dispatch and test_security_state_recovery import broader effect modules at top-level. They were not launched. No broad historical suite or duplicate 201/206 aggregate, and no reuse of prior pass as new result. Chosen existing bodies exact, no edits:
- B07 recovery of running checkpoint, classic uncertainty, retry refused; I01 real private manual input publication/readback; I11 orphan publication after checkpoint failure refused without adopt/retry; R01 retry of fully selected terminal runner, derived report; R09 actual Handler AST verified list/detail/download and stale handle refusal.
- L01 existing writer reservation comparison no results inventory; L02 anchored read-only query/no creation; L05 missing/changed anchor/read failure denies.
- All INT01/03–08 original (including NZ217 corrected public-handle/rotation oracle) and actual Node INT02. INT04 callback exactly once, actual receipt/no replay and descriptor read/write boundaries retained, no contradictory positivity.

Five new bounded Q01–Q05 methods because original tests did not collectively exercise the affected call sites with the new actual read-only connector. Reuse exact ClassicProvenance and Pairing fixtures/real private SQLite, no effect modules enabled:
1. Q01 first absent DB/anchor, all_missions and recover no creation, get refusal, actual auth.startup_recover creates through its explicit trusted writer boundary. Existing anchored authority-only store with no missions table stays byte-identical on reads/recover and does not create missions table until explicit startup writer. Existing anchored store empty inventory, stopped=0.
2. Q02 planning recovery interrupts persisted state, preserves existing uncertainty, running task gets uncertain. Actual classic_state passes planning then refuses interrupted; exact app.check_legacy_idle function AST refuses planning or locked store, permits recovered idle. No live server import.
3. Q03 actual authenticated fake HTTP list/detail/download/manual prompt all pass on correct selected receipt and digest. Actual private DB EXCLUSIVE lock causes four bounded 400 refusals, no raw output/prompt/handle and no safe reader calls; after release same exact bytes again. Existing export policy synthetic permit used only for the fixture.
4. Q04 actual configure/edit/dataset attach/start/retry/resume call sites refuse when DB locked before mutation or callback; positive configure/edit/attach and start/resume admitted persisted checkpoint tested after release (worker Thread mock, no product execution; parameter-validation stub returns bounded fixture). R01 separately tests retry on completed selected outputs. No claims about real provider/native execution.
5. Q05 actual DELETE→WAL setup only on a private synthetic fixture, explicitly verifies product read connector refuses unsupported WAL, get/all_missions/handle denied, public artifacts empty, mode remains WAL and anchor unchanged. No real product journal conversion/config change.

## Results

Linux isolated private temp; Python3.13.5 absolute /usr/bin/python3 -I -S -B, env-i, PATH=/usr/bin:/bin, LC_ALL=C.UTF-8. Node absolute /opt/codex/runtimes/codex-primary-runtime/dependencies/node/bin/node version v24.24.0, SHA256 564f3d4289b0ce68b048c6ec3555e7b37154ff4419409c7f1319ab211609d9cd. Static syntax both static/ui.js and tests/test_hardening_integration_ui.js EXIT0, original actual Node VM with permission model and exact preload sha 742b82f02df909e9b862b6117c9ce999ea5ef06b88aa8221356cf5efcdf606b3, INT02 PASS EXIT0, 0 forbidden, no browser/live UI.

- Full INT Python once: 7/7 entered once PASS, 6.113s exit0, no FAIL/ERROR/SKIP, zero forbidden audit. INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION PASS.
- Targeted caller campaign once: 13/13 entered once PASS (8 unchanged historical plus 5 new Q01-Q05), 15.208s exit0, zero FAIL/ERROR/SKIP and zero forbidden. Original guard both times: exact benign descriptor open/exclusive/link/replace/unlink positive and all 13 expected negative cases; exact call context cleared; no unintentional guard refusals. No retry.
- Total this mandate only: 20 Python distinct bodies PASS once plus 1 actual Node VM oracle; all 8 INT oracles PASS. Not requalification of all old historical hundreds. All 47 pre/post SHA256 identical (44 base source, 1 new fixture, 2 ephemeral harness/guard). Private INT/target/Node temp dirs all zero remaining. No product source change, external network/PC/Codex/provider/M130/native/CI/main/merge/deployment or credentials.

The actual DELETE shared reader can still delay writer COMMIT; L01 only compares reserved-writer contention, not physical STOP persistence bound. NZ220 prior controlled held reader evidence and fast STOP latch/persistence distinction unchanged, L04 not rerun here. Source test scope and independent review remain required for deployment, native H03-F01/R3-B/physical and bounded stop remain HOLD.

## Reproduction and logs

Exactly stage manifest below, compile all sources, verify Node absolute path version and syntax. Use separate owner-only private temp directories (not repo/PC), run original INT harness once and selector-only adaptation target once. From source tree:

```sh
NODE=/opt/codex/runtimes/codex-primary-runtime/dependencies/node/bin/node
"$NODE" --version
"$NODE" --check static/ui.js
"$NODE" --check tests/test_hardening_integration_ui.js
/usr/bin/python3 -I -S -B tests/nz214_int_campaign.py --emit-node-guard > "$BASE/node-guard.js"
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME="$PRIVATE_INT" TMPDIR="$PRIVATE_INT" /usr/bin/python3 -I -S -B tests/nz214_int_campaign.py
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME="$PRIVATE_NODE" TMPDIR="$PRIVATE_NODE" "$NODE" --permission --allow-fs-read="$BASE/source" --allow-fs-read="$BASE/node-guard.js" --require "$BASE/node-guard.js" tests/test_hardening_integration_ui.js
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME="$PRIVATE_TARGET" TMPDIR="$PRIVATE_TARGET" /usr/bin/python3 -I -S -B "$BASE/targeted.py"
```

### Full INT Python output (EXIT0)

```text
POSITIVE_PASS real descriptor open/exclusive/link/replace/unlink
NEGATIVE_PASS exterior descriptor exterior_dir_fd
NEGATIVE_PASS closed descriptor invalid_dir_fd
NEGATIVE_PASS traversal unsafe_component
NEGATIVE_PASS multi-component unsafe_component
NEGATIVE_PASS symlink symlink_leaf
NEGATIVE_PASS contextless relative write unbound_relative_open
NEGATIVE_PASS exterior rename exterior_namespace
NEGATIVE_PASS exterior link exterior_namespace
NEGATIVE_PASS exterior cleanup exterior_namespace
NEGATIVE_PASS synthetic socket audit socket.connect
NEGATIVE_PASS synthetic subprocess audit subprocess.Popen
NEGATIVE_PASS synthetic credential audit credential_path
NEGATIVE_PASS synthetic exterior sqlite audit sqlite_exterior
PREFLIGHT_EXPECTED_DENIALS 13 [('preflight', 'exterior_dir_fd'), ('preflight', 'invalid_dir_fd'), ('preflight', 'unsafe_component'), ('preflight', 'unsafe_component'), ('preflight', 'symlink_leaf'), ('preflight', 'unbound_relative_open'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'socket.connect'), ('preflight', 'subprocess.Popen'), ('preflight', 'credential_path'), ('preflight', 'sqlite_exterior')]
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 7
test_int01_paired_projection (test_hardening_integration.HardeningIntegration.test_int01_paired_projection) ... ok
ORACLE test_int01_paired_projection PASS entered 1 denied 0 relative_write 1
test_int03_stop_before_dispatch (test_hardening_integration.HardeningIntegration.test_int03_stop_before_dispatch) ... ok
ORACLE test_int03_stop_before_dispatch PASS entered 1 denied 0 relative_write 0
test_int04_stop_in_callback (test_hardening_integration.HardeningIntegration.test_int04_stop_in_callback) ... ok
ORACLE test_int04_stop_in_callback PASS entered 1 denied 0 relative_write 1
test_int05_binding_limits (test_hardening_integration.HardeningIntegration.test_int05_binding_limits) ... ok
ORACLE test_int05_binding_limits PASS entered 1 denied 0 relative_write 1
test_int06_one_anchor_two_namespaces (test_hardening_integration.HardeningIntegration.test_int06_one_anchor_two_namespaces) ... ok
ORACLE test_int06_one_anchor_two_namespaces PASS entered 1 denied 0 relative_write 4
test_int07_hold_after_reload (test_hardening_integration.HardeningIntegration.test_int07_hold_after_reload) ... ok
ORACLE test_int07_hold_after_reload PASS entered 1 denied 0 relative_write 5
test_int08_shared_reader_capture (test_hardening_integration.HardeningIntegration.test_int08_shared_reader_capture) ... ok
ORACLE test_int08_shared_reader_capture PASS entered 1 denied 0 relative_write 4

----------------------------------------------------------------------
Ran 7 tests in 6.113s

OK
METHODS 7 PASS 7 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 7 ['test_int01_paired_projection', 'test_int03_stop_before_dispatch', 'test_int04_stop_in_callback', 'test_int05_binding_limits', 'test_int06_one_anchor_two_namespaces', 'test_int07_hold_after_reload', 'test_int08_shared_reader_capture']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION PASS
```

### Node VM output (EXIT0)

```text
INT02 PASS
NODE_FORBIDDEN_ATTEMPTS 0 []
```

### Full targeted output (EXIT0)

```text
POSITIVE_PASS real descriptor open/exclusive/link/replace/unlink
NEGATIVE_PASS exterior descriptor exterior_dir_fd
NEGATIVE_PASS closed descriptor invalid_dir_fd
NEGATIVE_PASS traversal unsafe_component
NEGATIVE_PASS multi-component unsafe_component
NEGATIVE_PASS symlink symlink_leaf
NEGATIVE_PASS contextless relative write unbound_relative_open
NEGATIVE_PASS exterior rename exterior_namespace
NEGATIVE_PASS exterior link exterior_namespace
NEGATIVE_PASS exterior cleanup exterior_namespace
NEGATIVE_PASS synthetic socket audit socket.connect
NEGATIVE_PASS synthetic subprocess audit subprocess.Popen
NEGATIVE_PASS synthetic credential audit credential_path
NEGATIVE_PASS synthetic exterior sqlite audit sqlite_exterior
PREFLIGHT_EXPECTED_DENIALS 13 [('preflight', 'exterior_dir_fd'), ('preflight', 'invalid_dir_fd'), ('preflight', 'unsafe_component'), ('preflight', 'unsafe_component'), ('preflight', 'symlink_leaf'), ('preflight', 'unbound_relative_open'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'exterior_namespace'), ('preflight', 'socket.connect'), ('preflight', 'subprocess.Popen'), ('preflight', 'credential_path'), ('preflight', 'sqlite_exterior')]
SELECTED ['test_b07_crash_before_task_selection', 'test_i01_submit_input_only', 'test_i11_input_publish_checkpoint_failure_orphan_refused', 'test_r01_all_selected_report_and_terminal_runner', 'test_r09_list_detail_download_share_virtual_identity'] ['test_l01_reserved_writer_no_results_inventory_and_projection', 'test_l02_anchored_query_only_no_writes_or_creation', 'test_l05_read_error_missing_stale_anchor_fail_closed'] Q01-Q05
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 13
test_b07_crash_before_task_selection (test_classic_artifact_provenance.ClassicProvenance.test_b07_crash_before_task_selection) ... ok
ORACLE test_b07_crash_before_task_selection PASS entered 1 denied 0 relative_write 1
test_i01_submit_input_only (test_classic_artifact_provenance.ClassicProvenance.test_i01_submit_input_only) ... ok
ORACLE test_i01_submit_input_only PASS entered 1 denied 0 relative_write 1
test_i11_input_publish_checkpoint_failure_orphan_refused (test_classic_artifact_provenance.ClassicProvenance.test_i11_input_publish_checkpoint_failure_orphan_refused) ... ok
ORACLE test_i11_input_publish_checkpoint_failure_orphan_refused PASS entered 1 denied 0 relative_write 1
test_r01_all_selected_report_and_terminal_runner (test_classic_artifact_provenance.ClassicProvenance.test_r01_all_selected_report_and_terminal_runner) ... ok
ORACLE test_r01_all_selected_report_and_terminal_runner PASS entered 1 denied 0 relative_write 2
test_r09_list_detail_download_share_virtual_identity (test_classic_artifact_provenance.ClassicProvenance.test_r09_list_detail_download_share_virtual_identity) ... ok
ORACLE test_r09_list_detail_download_share_virtual_identity PASS entered 1 denied 0 relative_write 3
test_l01_reserved_writer_no_results_inventory_and_projection (test_nz220_public_read_liveness.PublicReadLiveness.test_l01_reserved_writer_no_results_inventory_and_projection) ... L01 journal=delete reserved writer held; original connect BUSY ns 1213749 candidate list/get/projection ns 17866801
ok
ORACLE test_l01_reserved_writer_no_results_inventory_and_projection PASS entered 1 denied 0 relative_write 0
test_l02_anchored_query_only_no_writes_or_creation (test_nz220_public_read_liveness.PublicReadLiveness.test_l02_anchored_query_only_no_writes_or_creation) ... ok
ORACLE test_l02_anchored_query_only_no_writes_or_creation PASS entered 1 denied 0 relative_write 0
test_l05_read_error_missing_stale_anchor_fail_closed (test_nz220_public_read_liveness.PublicReadLiveness.test_l05_read_error_missing_stale_anchor_fail_closed) ... ok
ORACLE test_l05_read_error_missing_stale_anchor_fail_closed PASS entered 1 denied 0 relative_write 1
test_q01_absent_and_anchored_no_missions_startup (test_nz242_changed_read_callers.ChangedReadCallers.test_q01_absent_and_anchored_no_missions_startup) ... ok
ORACLE test_q01_absent_and_anchored_no_missions_startup PASS entered 1 denied 0 relative_write 0
test_q02_planning_recovery_classic_state_and_coexistence (test_nz242_changed_read_callers.ChangedReadCallers.test_q02_planning_recovery_classic_state_and_coexistence) ... ok
ORACLE test_q02_planning_recovery_classic_state_and_coexistence PASS entered 1 denied 0 relative_write 0
test_q03_locked_list_detail_download_prompt_refuse_before_read (test_nz242_changed_read_callers.ChangedReadCallers.test_q03_locked_list_detail_download_prompt_refuse_before_read) ... ok
ORACLE test_q03_locked_list_detail_download_prompt_refuse_before_read PASS entered 1 denied 0 relative_write 2
test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume (test_nz242_changed_read_callers.ChangedReadCallers.test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume) ... ok
ORACLE test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume PASS entered 1 denied 0 relative_write 1
test_q05_unsupported_wal_denied_without_conversion (test_nz242_changed_read_callers.ChangedReadCallers.test_q05_unsupported_wal_denied_without_conversion) ... ok
ORACLE test_q05_unsupported_wal_denied_without_conversion PASS entered 1 denied 0 relative_write 1

----------------------------------------------------------------------
Ran 13 tests in 15.208s

OK
METHODS 13 PASS 13 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 13 ['test_b07_crash_before_task_selection', 'test_i01_submit_input_only', 'test_i11_input_publish_checkpoint_failure_orphan_refused', 'test_r01_all_selected_report_and_terminal_runner', 'test_r09_list_detail_download_share_virtual_identity', 'test_l01_reserved_writer_no_results_inventory_and_projection', 'test_l02_anchored_query_only_no_writes_or_creation', 'test_l05_read_error_missing_stale_anchor_fail_closed', 'test_q01_absent_and_anchored_no_missions_startup', 'test_q02_planning_recovery_classic_state_and_coexistence', 'test_q03_locked_list_detail_download_prompt_refuse_before_read', 'test_q04_mutating_callers_locked_then_configure_edit_attach_start_resume', 'test_q05_unsupported_wal_denied_without_conversion']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
```

PRE_POST_MATCH 47/47; PRIVATE int/target/node REMAINING 0; HASH_EXIT=0.

### Exact targeted selector-only diff (from original NZ214 unchanged guard; SHA256 b4e3718d5dfc6686c11fef9fe87848011e7d79b3a3e390770f802b4c89aad691)

```diff
--- tests/nz214_int_campaign.py
+++ targeted.py
@@ -338,13 +338,18 @@
     raise
 blocked.clear()
 current="import_and_collect"
-import test_hardening_integration as test
+import test_hardening_integration as integration
+import test_classic_artifact_provenance as classic
+import test_nz220_public_read_liveness as liveness
+import test_nz242_changed_read_callers as targeted
 entered=[]
 
-
 def profile(frame,event,arg):
-    if (event=="call" and frame.f_code.co_filename==str(work/"tests/test_hardening_integration.py")
-            and frame.f_code.co_name.startswith("test_int")):
+    if (event=="call" and frame.f_code.co_filename in
+        (str(work/"tests/test_classic_artifact_provenance.py"),
+         str(work/"tests/test_nz220_public_read_liveness.py"),
+         str(work/"tests/test_nz242_changed_read_callers.py"))
+            and frame.f_code.co_name.startswith("test_")):
         entered.append(frame.f_code.co_name)
 
 
@@ -366,10 +371,23 @@
         super().stopTest(test)
 
 
-suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.HardeningIntegration)
+classic_names=[
+    "test_b07_crash_before_task_selection",
+    "test_i01_submit_input_only",
+    "test_i11_input_publish_checkpoint_failure_orphan_refused",
+    "test_r01_all_selected_report_and_terminal_runner",
+    "test_r09_list_detail_download_share_virtual_identity"]
+read_names=[
+    "test_l01_reserved_writer_no_results_inventory_and_projection",
+    "test_l02_anchored_query_only_no_writes_or_creation",
+    "test_l05_read_error_missing_stale_anchor_fail_closed"]
+suite=unittest.TestSuite([classic.ClassicProvenance(n) for n in classic_names]+
+                        [liveness.PublicReadLiveness(n) for n in read_names]+
+                        list(unittest.defaultTestLoader.loadTestsFromTestCase(targeted.ChangedReadCallers)))
+print("SELECTED",classic_names,read_names,"Q01-Q05",flush=True)
 print("PYTHON",sys.version.replace("\n"," "),flush=True)
 print("COLLECTED",suite.countTestCases(),flush=True)
-if suite.countTestCases()!=7 or blocked:
+if suite.countTestCases()!=13 or blocked:
     raise SystemExit("pre-campaign collection/guard mismatch")
 sys.setprofile(profile)
 try:
@@ -383,8 +401,6 @@
 print("FORBIDDEN_AUDIT_ATTEMPTS",len(blocked),blocked)
 print("EXACT_CALL_CONTEXT_CLEARED",permit.get() is None)
 print("PRIVATE_TMP_REMAINING",len(list(private.iterdir())))
-print("INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION",
-      "PASS" if result.wasSuccessful() and not blocked and entered.count("test_int04_stop_in_callback")==1 else "NOT_QUALIFIED")
-raise SystemExit(0 if result.wasSuccessful() and len(entered)==7 and len(set(entered))==7
+raise SystemExit(0 if result.wasSuccessful() and len(entered)==13 and len(set(entered))==13
                  and not blocked and not result.skipped and permit.get() is None
                  and not list(private.iterdir()) else 1)
```

### Exact staged Git blob manifest (base vs candidate; report self excluded)

```json
{
  "app.py": {
    "base": "91dc478cc5e6d89a85ac52cab6467b0cbe65a0bd",
    "candidate": "91dc478cc5e6d89a85ac52cab6467b0cbe65a0bd"
  },
  "autonomous_engine.py": {
    "base": "29d3f609cb3972ff9fdf4749f511a82b4eab53b3",
    "candidate": "29d3f609cb3972ff9fdf4749f511a82b4eab53b3"
  },
  "autonomous_tools.py": {
    "base": "2f930cf18a5123d451e902f755c83af249502b3e",
    "candidate": "2f930cf18a5123d451e902f755c83af249502b3e"
  },
  "capacity.py": {
    "base": "142c44dec60eb43cec6354676655cdabbe429aca",
    "candidate": "142c44dec60eb43cec6354676655cdabbe429aca"
  },
  "cle_budget.py": {
    "base": "a4eb9e978ed63dc391dc66520b90b484804f9a18",
    "candidate": "a4eb9e978ed63dc391dc66520b90b484804f9a18"
  },
  "engine.py": {
    "base": "d0ddf32215192a06221a4c21de24f690fe9f15f8",
    "candidate": "d0ddf32215192a06221a4c21de24f690fe9f15f8"
  },
  "engineering_execution.py": {
    "base": "6162c8afaf03ce8713a2b62093bf617f8427cdf4",
    "candidate": "6162c8afaf03ce8713a2b62093bf617f8427cdf4"
  },
  "engineering_specs.py": {
    "base": "83976472131ceb08b46e7edd5cf287edd2391e6b",
    "candidate": "83976472131ceb08b46e7edd5cf287edd2391e6b"
  },
  "evidence_integrity.py": {
    "base": "961c675c3d18b029feb94ac84179d6f6a8b6caf0",
    "candidate": "961c675c3d18b029feb94ac84179d6f6a8b6caf0"
  },
  "execution_authority.py": {
    "base": "6c6aa5fc6128f7012c2903917b1e368f95bb2027",
    "candidate": "6c6aa5fc6128f7012c2903917b1e368f95bb2027"
  },
  "experience_errors.py": {
    "base": "eabdba12f90d5823392188de59e35f8ae6a48da5",
    "candidate": "eabdba12f90d5823392188de59e35f8ae6a48da5"
  },
  "experience_journal.py": {
    "base": "43cc47b7922d65d7b5b3582b5ed3440cce0f7055",
    "candidate": "43cc47b7922d65d7b5b3582b5ed3440cce0f7055"
  },
  "external_providers.py": {
    "base": "0a66c28cf3b7e8f550ade86df3a79e775b037e2f",
    "candidate": "0a66c28cf3b7e8f550ade86df3a79e775b037e2f"
  },
  "gemini_api.py": {
    "base": "a590083e81298659c8445fcaa8ece8e8b37f5bf1",
    "candidate": "a590083e81298659c8445fcaa8ece8e8b37f5bf1"
  },
  "http_routes.py": {
    "base": "bfd541affb18e8137bcaf21ab88ab774e4b3151a",
    "candidate": "bfd541affb18e8137bcaf21ab88ab774e4b3151a"
  },
  "identity.py": {
    "base": "e0293de7b9f44ac65fd6b5ebb2701997e57a60b6",
    "candidate": "e0293de7b9f44ac65fd6b5ebb2701997e57a60b6"
  },
  "model_family.py": {
    "base": "97817cc9f6628bb62121bea3aeb88b7c207c5290",
    "candidate": "97817cc9f6628bb62121bea3aeb88b7c207c5290"
  },
  "profile_guard.py": {
    "base": "4d9a34580383ef264a0a79c5c3efda6d6474be8b",
    "candidate": "4d9a34580383ef264a0a79c5c3efda6d6474be8b"
  },
  "research_tools.py": {
    "base": "2c154500a5ac9be0b52a98a09a89f5d69ea919ef",
    "candidate": "2c154500a5ac9be0b52a98a09a89f5d69ea919ef"
  },
  "restricted_policy.py": {
    "base": "f4ed54456b37e55617612e89a9b03c0a4590f230",
    "candidate": "f4ed54456b37e55617612e89a9b03c0a4590f230"
  },
  "safe_artifacts.py": {
    "base": "2938cce11103022a8e30e668fd3dbd5c2e139495",
    "candidate": "2938cce11103022a8e30e668fd3dbd5c2e139495"
  },
  "secure_http.py": {
    "base": "e513ae7986e8f0adc8d3e46061eb5426d6d1daba",
    "candidate": "e513ae7986e8f0adc8d3e46061eb5426d6d1daba"
  },
  "security_control.py": {
    "base": "16510ebe04ec0863fe655cc7fbe1e6c9933e2be1",
    "candidate": "16510ebe04ec0863fe655cc7fbe1e6c9933e2be1"
  },
  "security_state.py": {
    "base": "abe222154d4abba909bb56fc9d57353cba9fd6ec",
    "candidate": "abe222154d4abba909bb56fc9d57353cba9fd6ec"
  },
  "static/index.html": {
    "base": "677f3671ea78c3db95b3eadc3329b4341b2cc483",
    "candidate": "677f3671ea78c3db95b3eadc3329b4341b2cc483"
  },
  "static/ui.js": {
    "base": "39bfb06fa154d9524db9d2f049f4c3c225082e85",
    "candidate": "39bfb06fa154d9524db9d2f049f4c3c225082e85"
  },
  "stop_signal.py": {
    "base": "00a61daab3bd85dfe53572ec146e9d4b692fec0d",
    "candidate": "00a61daab3bd85dfe53572ec146e9d4b692fec0d"
  },
  "storage_paths.py": {
    "base": "2a74a54b2cd6e0c559ae2f75166f3c374b893f3f",
    "candidate": "2a74a54b2cd6e0c559ae2f75166f3c374b893f3f"
  },
  "tests/nz214_int_campaign.py": {
    "base": "d6a4b336d061bc93857651a3240bc21e14c7bdb6",
    "candidate": "d6a4b336d061bc93857651a3240bc21e14c7bdb6"
  },
  "tests/test_artifact_provenance.py": {
    "base": "7e3b64dedad8715ca38024a1f4303e9ccad0a1d9",
    "candidate": "7e3b64dedad8715ca38024a1f4303e9ccad0a1d9"
  },
  "tests/test_classic_advisor_consent.py": {
    "base": "9bac28ddd5411b525538cec876ad9a3e4676c8d4",
    "candidate": "9bac28ddd5411b525538cec876ad9a3e4676c8d4"
  },
  "tests/test_classic_artifact_provenance.py": {
    "base": "9b2af1dc57be7b501b45bdeb9cf7b70899cc1caa",
    "candidate": "9b2af1dc57be7b501b45bdeb9cf7b70899cc1caa"
  },
  "tests/test_crossref_disclosure.py": {
    "base": "70292f3f03361251863bb2953921fec78a268a75",
    "candidate": "70292f3f03361251863bb2953921fec78a268a75"
  },
  "tests/test_engineering_publication_contract.py": {
    "base": "a496ceb62f86416d614d885dc5bae06d4237dc89",
    "candidate": "a496ceb62f86416d614d885dc5bae06d4237dc89"
  },
  "tests/test_hardening_integration.py": {
    "base": "0046bf6a5cbf929a4eae550e5d8e954b92e1b9cb",
    "candidate": "0046bf6a5cbf929a4eae550e5d8e954b92e1b9cb"
  },
  "tests/test_hardening_integration_ui.js": {
    "base": "b7463d940f6e6b3d79fff737a571a35376fdd5bf",
    "candidate": "b7463d940f6e6b3d79fff737a571a35376fdd5bf"
  },
  "tests/test_nz119_review_coverage.py": {
    "base": "96329646dbf12ea5ed1be59acc1d97f79cab01c6",
    "candidate": "96329646dbf12ea5ed1be59acc1d97f79cab01c6"
  },
  "tests/test_nz220_public_read_liveness.py": {
    "base": "2c01d4d6b4dd67acb2a07f2eadaf847e262479d0",
    "candidate": "2c01d4d6b4dd67acb2a07f2eadaf847e262479d0"
  },
  "tests/test_nz242_changed_read_callers.py": {
    "base": null,
    "candidate": "08eb185faa2e4091497537ca4c03a7b04d2698ea"
  },
  "tests/test_operator_pairing.py": {
    "base": "a78b4c48a22c444071a99038ad26be63ee2f0d99",
    "candidate": "a78b4c48a22c444071a99038ad26be63ee2f0d99"
  },
  "tests/test_operator_pairing_ui.js": {
    "base": "562bd6aadd5f26f8370729c356295abcd79eb7e1",
    "candidate": "562bd6aadd5f26f8370729c356295abcd79eb7e1"
  },
  "tests/test_secure_http_common_completeness.py": {
    "base": "750870770ea80f8dab3d1651fb7514e8a0f1b99d",
    "candidate": "750870770ea80f8dab3d1651fb7514e8a0f1b99d"
  },
  "tests/test_stop_admission.py": {
    "base": "3dd9ecd833287e19d77209caa967266b9335b992",
    "candidate": "3dd9ecd833287e19d77209caa967266b9335b992"
  },
  "tests/test_stop_status_ui.js": {
    "base": "3cdcfba6b595f6af82c660d71c0ac4d00abaec25",
    "candidate": "3cdcfba6b595f6af82c660d71c0ac4d00abaec25"
  },
  "tool_ecosystem.py": {
    "base": "a8171a6eb70db09b5e6ee73fbfeba94368dda337",
    "candidate": "a8171a6eb70db09b5e6ee73fbfeba94368dda337"
  }
}
```

### SHA256 pre/post manifest (47/47 identical)

```json
{
  "node-guard.js": "742b82f02df909e9b862b6117c9ce999ea5ef06b88aa8221356cf5efcdf606b3",
  "source/app.py": "4af288b9d26c068af22f975a00aea63445181ca83f7861523f8c74af35ea22f2",
  "source/autonomous_engine.py": "80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88",
  "source/autonomous_tools.py": "6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac",
  "source/capacity.py": "bb48ece50d55cb01dd6bae20ad1a7857311949914188c5080eb5fca9680b278e",
  "source/cle_budget.py": "cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2",
  "source/engine.py": "bb30295a1fe357e1b4240bc12f0c2118b1f65067f011046e55b5d8d486e38e57",
  "source/engineering_execution.py": "0b95a0356eea8db554ccf62afa28e30f54856645affa91004b1c55f775e4ebc6",
  "source/engineering_specs.py": "091c071f1458c77b11b629cfd5d894d282c5cc70b0b6c1b2f81c36546d07ec0a",
  "source/evidence_integrity.py": "d04f665a3d5416cddd5c62a735bc2c3e6d2cfc555f22e4bab02f5cffa7c1f8cb",
  "source/execution_authority.py": "528559f961b3bc3dee2ce740280598e31bced95f875c262d92a070df03605d2b",
  "source/experience_errors.py": "6c71ba0fa6a1927490cb6ed5560872aa3bcaee9c04bcd7ffc9b923ff78bcdd2b",
  "source/experience_journal.py": "e85577bafd8483344ac84d8127b8df97007b48eecdfc2e6a15c79b3eee217e40",
  "source/external_providers.py": "720838c3473a0b18bf270bc494e542dba931bbee8886519630704cd6b8606337",
  "source/gemini_api.py": "383581317a35092e637cc3411d47fd892d96e4f78dcc3f9e13412e44500a8474",
  "source/http_routes.py": "e97f29bf315d66c8fa2e1d6539c5923336c7e74acbe724c49fe1933ed350585f",
  "source/identity.py": "bc541f1010502e1a04fd625f0cf18572b15e2ba5c5e442219f0742dafa87cc46",
  "source/model_family.py": "3ed32ae5eb84b6d775156d7ac2c4f2860bd6d9bd3787c0e69427dd06dba17c1a",
  "source/profile_guard.py": "c3dc211a1c11945a90fd6b66404a9d7a13c438a8a2a626cbb9bc4622e1729b5e",
  "source/research_tools.py": "cf822c41f87abfb8518f86422d0f5aa27b7a5e286d8b8e1ea38060ee8628c572",
  "source/restricted_policy.py": "95eb51eed80f45a75366c8167a248ce6265b437e88e7f778930784c01d85e6e3",
  "source/safe_artifacts.py": "05d05f87e4cc4febb391a8bc05315c5e6d3ce6a0fd6a242ecc2775581fefa44a",
  "source/secure_http.py": "f90506262849ab034a79865ceef1704a750dddb4bdee69f549626a7241bf0608",
  "source/security_control.py": "5ddbd139deee0669dab0a9f66c38046b5f2a5bf7b8d399471bcdf716b99e3411",
  "source/security_state.py": "ed80e3eee7be96c008d515c9e680fa36753ea20c7e74ef49e24ad386eac1b425",
  "source/static/index.html": "83197a5d33841dddd015a61b26f2ea3b64cb786f2b5373c638dfa582af926fa9",
  "source/static/ui.js": "2361a2e2de53d62dc1216741a8eef5452009a6f8fcb3196665d00432cc720c53",
  "source/stop_signal.py": "e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b",
  "source/storage_paths.py": "b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741",
  "source/tests/nz214_int_campaign.py": "4aac65a195a5a57b574ae0ca30bf85570efaf66587efe6857cf485438a8eb503",
  "source/tests/test_artifact_provenance.py": "3b303753657e4e661d4a4ce4c9355c363f74c1900157ab30b39547dba2dbede8",
  "source/tests/test_classic_advisor_consent.py": "6a7ed53d8c8beb3e4c393b5844d26f4aaa55bf8b42edb8ed897aaf080e1ef39b",
  "source/tests/test_classic_artifact_provenance.py": "e21599174f642a9c2577bf6bd981ed808490cd990ea16c0239383bc3acf8d74a",
  "source/tests/test_crossref_disclosure.py": "9b173ceecf42cda3715b8803969c8b727fb7e8449043bb798ee8d9cd729ca6f9",
  "source/tests/test_engineering_publication_contract.py": "3ab65c2b11b478893850ff6978f9b3d24da301ac9955b9e03ef535a85b541489",
  "source/tests/test_hardening_integration.py": "a423af4319ebaddfe6260764dfd02f5ba24a26f3d9d40de3af0d91abaf5425d8",
  "source/tests/test_hardening_integration_ui.js": "7be7ef008e759f795a67ed0525279e2166969af1338a1d51a0681a87aaaa09d8",
  "source/tests/test_nz119_review_coverage.py": "497a905924fe2c6732148fdce5e4ef7730b2a69edc5e34c01e435859ba9928ed",
  "source/tests/test_nz220_public_read_liveness.py": "f68868b2062ebfb7a749651999a56cc34fa2ab50f0c133f54632e1a7a14402a6",
  "source/tests/test_nz242_changed_read_callers.py": "32138d41996962ba96520b5e31bd219a77fb7163b64506ef238b9b466dd3b99b",
  "source/tests/test_operator_pairing.py": "9cbfbdb048e2ba9af0f1f5886b21fe42337cc9e7cf795452a46a07848e6ef726",
  "source/tests/test_operator_pairing_ui.js": "23650dd4efef11871450d5326b0dec649b4cb79332257b5c3653b5582e105743",
  "source/tests/test_secure_http_common_completeness.py": "a0425b8073ab5dc4d994ad7cd1c5926c564de02b393934ed1f2d25d5efe20137",
  "source/tests/test_stop_admission.py": "bc26e3ee1e5570ab6dc1ded3a6069c6f1c0ae441cd479d0162837d9fea13e448",
  "source/tests/test_stop_status_ui.js": "e9f23283e5a521dbc0d05ea42b156946529e0ed3c0c7daeb42eb4ee899c0b2c9",
  "source/tool_ecosystem.py": "e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e",
  "targeted.py": "b4e3718d5dfc6686c11fef9fe87848011e7d79b3a3e390770f802b4c89aad691"
}
```

