# NZ-217 — Public Artifact Identity V1

Disposition: CANDIDATE_FOCUSED_SYNTHETIC_PASS (two explicitly distinguished campaigns; not a full INT or deployment qualification). Exact base d397090e3628ed012d7182f96bb7cbfd24229d18, tree 1ca13d66038eb2a6c82782a143fed7de1d79eb32. Exact authorized branch candidate/nz217-classic-public-artifact-identity. No main/merge, new permission, provider, PC, native, WSL/WSB, M130, CI, or deployment. Learning OFF, Restricted, Free-only.

## Scope and design

- engine.py introduces a versioned identifier `artifact-v1-<64 lowercase hex>`. Canonical SHA-256 uses existing security_control.result_record_digest (sorted ASCII JSON, separators comma and colon, no nonfinite values). Leaf fields are domain nazera.classic.artifact.v1, mission_id, task_id, attempt, execution_id, receipt_sha256 (digest of actual selected anchored receipt), path (internal leaf path) and sha256 (captured bytes). Derived domain nazera.classic.derived-report.v1 binds mission_id, current verified virtual identity and SHA-256 of exact derived bytes. No DB/table/key/schema migration. Handle is not secret and grants no authority.
- _public_artifact_snapshot obtains BEGIN IMMEDIATE and exact fresh checkpoint, joins SecurityControl.in_transaction, uses _current_classic_snapshots with one DAG cache and bounded shared 40 MiB budget. Actual selected receipt, state, cleanup, source closure, task and attempt are validated by the existing anchored checks. safe.classic_snapshots verifies manifest, folder identity, exact bytes and file identity. _derive_classic_report_checked shares that cache; public derived metadata and bytes derive from those same snapshots. Existing _derive_classic_report internal wrapper retains its original checks and behavior. No second open after handle match. Transaction serializes checkpoint/ledger writes, **not** hostile filesystem changes or coordinated rollback; result is verified captured bytes in the admitted read, not promise that storage cannot change after capture. Host remains trusted. A stale supplied public checkpoint yields no positive handles. Shared cap can conservatively withhold later outputs when exhausted.
- Public task.artifact, detail artifacts and final_artifact.name contain handles; artifact_names is a volatile mapping to fixed safe basenames result.md, sources.json, wind.csv, parameters.json, report.md. No raw classic path/attempt/execution in structural public artifact metadata. The derived metadata retains its digest/identity/provenance fields. The verified downloaded report payload itself is unchanged, including its intentional internal provenance header, as required by the exact-byte report contract; this is not redaction of arbitrary operator input or artifact contents. If operator wants to suppress those identifiers even *inside* the report payload, that requires separate public report content semantics, not silently rewriting existing verified bytes. No unauthorized disclosure incident is claimed.
- app.py existing authenticated GET now calls read_public_artifact, rebuilds current exact selection and downloads the returned bytes and safe name. Strict fullmatch, duplicate/collision globally refused, no raw URL fallback, no old list authority. Existing parser accepts the canonical ASCII segment without change to http_routes.py. Old raw-path URLs cease working; clients must refresh list/detail and use handle/mapping. Internal artifacts, artifact_receipts, read_artifact, read_result, lab_inputs, internal storage and all ledger/capture/schema/auth pairing/STOP code are unchanged. Autonomous route is unchanged.
- UI uses textContent via el and validated fixed names, encoded handle URL, no raw path fallback. JS syntax and actual render snippet tested in mock VM, not browser/live server.
- INT01 retains authenticated equality, 403, absent mid, rotation/new session equality; exact task handle membership count one and absence of path/attempt/execution; added real mocked HTTP download before/after pairing rotation (A08), with existing export policy mocked just for synthetic output. C03 and R01/R04/R09/R10 public contract assertions adapted; _nz142_hold now checks both original internal virtual name and public handle when supplied. R02/R03 and prior internal artifact/receipt assertions preserved. B13/B14 unchanged. No other historical corps altered. A01–A07 added as distinct methods, A08 covered by INT01.
- A05 verifies another positively selected mission in the same store, unknown handle and forced collision. A01/A07 verify no reopen via classic_snapshots call count.

## Qualification

Exact 43 Git blobs staged from base and verified; candidate delta five staged source/test paths (38 identical). Linux private temp, Python 3.13.5 absolute /usr/bin/python3 -I -S -B, env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME/TMPDIR private. Original tests/nz214_int_campaign.py unchanged; campaign harness is only an ephemeral selector/profiler/count adapter, source diff below. Original positive descriptor preflight and 13 negative controls ran before each campaign. No real prohibited effect; first campaign reports one denied audit attempt (unbound_relative_open during A03 error handling), not a clean campaign; no guard relaxed. Node v24.24.0 absolute /opt/codex/runtimes/codex-primary-runtime/dependencies/node/bin/node, SHA256 564f3d4289b0ce68b048c6ec3555e7b37154ff4419409c7f1319ab211609d9cd, syntax exit 0; original NZ214 emitted preload and permission model, no network/child/native grants; focused VM exit 0.

**Campaign 1**: 28 collected/entered, 27 PASS, 0 FAIL, 1 ERROR, 0 SKIP, exit 1, 78.730s; INT01/A08 PASS, 20 historical focused PASS, A01/A02/A04–A07 PASS, A03 ERROR. One denied audit attempt unbound_relative_open reported under A03; 46/46 pre/post SHA equal, fixture private directory empty, exact-call context cleared. A03's new test incorrectly queried an old non-superseded selected receipt *after* admitting a new leaf: base security_control.py 1062–65 marks old attempt superseded on reserve, 1109–1114 denies it. This is a new fixture sequencing error, not evidence that the old handle was accepted. No product delta followed the campaign. No blind or full-suite retry.

**Campaign 2 only A03**: corrected only the new A03 body, checking old handle denial while previous receipt still selected/non-superseded *before* reserve, then exact new unselected receipt and old receipt/handle denial after reservation. The original source oracles and other 84 class methods were byte-identical by ast.get_source_segment comparison. Same guard, selector one only; 1 entered 1 PASS, no FAIL/ERROR/SKIP, zero denied, exit 0, 1.325s; 47/47 pre/post SHA equal. All 28 distinct selected Python oracles have passing executions across the two campaigns on byte-identical product sources, NOT 28/28 in a single clean run. 29 actual entries, one historical A03 ERROR retained. No full 8 INT rerun; historical five not rerun. No claim of full integrated/native/physical acceptance. H03-F01/R3-B/native and physical HOLD unchanged. No source changes after second campaign.

### Exact commands

Stage manifest below into a private source directory. Use a distinct private empty TMPDIR. Apply the corresponding harness-only patch to the exact NZ214 harness as campaign.py or campaign-a03.py outside the source dir, then run from source:

```sh
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME="$PRIVATE" TMPDIR="$PRIVATE" /usr/bin/python3 -I -S -B "$BASE/campaign.py"
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME="$PRIVATE" TMPDIR="$PRIVATE" /usr/bin/python3 -I -S -B "$BASE/campaign-a03.py"
# Node preflight then focused VM: exact original NZ214 emitted preload
/usr/bin/python3 -I -S -B tests/nz214_int_campaign.py --emit-node-guard > "$BASE/node-guard.js"
NODE=/opt/codex/runtimes/codex-primary-runtime/dependencies/node/bin/node
"$NODE" --version
"$NODE" --check static/ui.js
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME="$PRIVATE" TMPDIR="$PRIVATE" "$NODE" --permission --allow-fs-read="$BASE/source" --allow-fs-read="$BASE/node-guard.js" --allow-fs-read="$BASE/focused-ui.js" --require "$BASE/node-guard.js" "$BASE/focused-ui.js"
```

### Full campaign 1 output (exit 1)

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
COLLECTED 28
test_int01_paired_projection (test_hardening_integration.HardeningIntegration.test_int01_paired_projection) ... ok
ORACLE test_int01_paired_projection PASS entered 1 denied 0 relative_write 1
test_a01_stable_handle_exact_bytes_and_safe_name_single_capture (test_classic_artifact_provenance.ClassicProvenance.test_a01_stable_handle_exact_bytes_and_safe_name_single_capture) ... ok
ORACLE test_a01_stable_handle_exact_bytes_and_safe_name_single_capture PASS entered 1 denied 0 relative_write 1
test_a02_same_bytes_reselection_changes_identity (test_classic_artifact_provenance.ClassicProvenance.test_a02_same_bytes_reselection_changes_identity) ... ok
ORACLE test_a02_same_bytes_reselection_changes_identity PASS entered 1 denied 0 relative_write 2
test_a03_unselected_new_attempt_denies_old (test_classic_artifact_provenance.ClassicProvenance.test_a03_unselected_new_attempt_denies_old) ... ERROR
ORACLE test_a03_unselected_new_attempt_denies_old ERROR entered 1 denied 1 relative_write 2
test_a04_changed_bytes_and_replacement_identity (test_classic_artifact_provenance.ClassicProvenance.test_a04_changed_bytes_and_replacement_identity) ... ok
ORACLE test_a04_changed_bytes_and_replacement_identity PASS entered 1 denied 0 relative_write 1
test_a05_unknown_cross_mission_and_ambiguous_handles (test_classic_artifact_provenance.ClassicProvenance.test_a05_unknown_cross_mission_and_ambiguous_handles) ... ok
ORACLE test_a05_unknown_cross_mission_and_ambiguous_handles PASS entered 1 denied 0 relative_write 3
test_a06_raw_path_and_wrong_version_no_fallback (test_classic_artifact_provenance.ClassicProvenance.test_a06_raw_path_and_wrong_version_no_fallback) ... ok
ORACLE test_a06_raw_path_and_wrong_version_no_fallback PASS entered 1 denied 0 relative_write 1
test_a07_derived_handle_current_snapshot_and_stale_denial (test_classic_artifact_provenance.ClassicProvenance.test_a07_derived_handle_current_snapshot_and_stale_denial) ... ok
ORACLE test_a07_derived_handle_current_snapshot_and_stale_denial PASS entered 1 denied 0 relative_write 3
test_b13_legacy_manual_dataset_not_output (test_classic_artifact_provenance.ClassicProvenance.test_b13_legacy_manual_dataset_not_output) ... ok
ORACLE test_b13_legacy_manual_dataset_not_output PASS entered 1 denied 0 relative_write 4
test_b14_qualified_dependencies_download_and_report_hold (test_classic_artifact_provenance.ClassicProvenance.test_b14_qualified_dependencies_download_and_report_hold) ... ok
ORACLE test_b14_qualified_dependencies_download_and_report_hold PASS entered 1 denied 0 relative_write 2
test_b16_selection_cannot_be_forged_in_checkpoint (test_classic_artifact_provenance.ClassicProvenance.test_b16_selection_cannot_be_forged_in_checkpoint) ... ok
ORACLE test_b16_selection_cannot_be_forged_in_checkpoint PASS entered 1 denied 0 relative_write 2
test_b17_revise_without_selection_no_dependency_reopen_or_dispatch (test_classic_artifact_provenance.ClassicProvenance.test_b17_revise_without_selection_no_dependency_reopen_or_dispatch) ... ok
ORACLE test_b17_revise_without_selection_no_dependency_reopen_or_dispatch PASS entered 1 denied 0 relative_write 3
test_c03_public_projection_no_internal_feedback_or_arbitrary_output (test_classic_artifact_provenance.ClassicProvenance.test_c03_public_projection_no_internal_feedback_or_arbitrary_output) ... ok
ORACLE test_c03_public_projection_no_internal_feedback_or_arbitrary_output PASS entered 1 denied 0 relative_write 1
test_d01_persisted_uncertain_blocks_transitive_consumption (test_classic_artifact_provenance.ClassicProvenance.test_d01_persisted_uncertain_blocks_transitive_consumption) ... ok
ORACLE test_d01_persisted_uncertain_blocks_transitive_consumption PASS entered 1 denied 0 relative_write 2
test_i07_public_download_ui (test_classic_artifact_provenance.ClassicProvenance.test_i07_public_download_ui) ... ok
ORACLE test_i07_public_download_ui PASS entered 1 denied 0 relative_write 1
test_r01_all_selected_report_and_terminal_runner (test_classic_artifact_provenance.ClassicProvenance.test_r01_all_selected_report_and_terminal_runner) ... ok
ORACLE test_r01_all_selected_report_and_terminal_runner PASS entered 1 denied 0 relative_write 2
test_r02_determinism_exact_bytes_and_provenance (test_classic_artifact_provenance.ClassicProvenance.test_r02_determinism_exact_bytes_and_provenance) ... ok
ORACLE test_r02_determinism_exact_bytes_and_provenance PASS entered 1 denied 0 relative_write 2
test_r03_stale_checkpoint_cannot_derive_or_read (test_classic_artifact_provenance.ClassicProvenance.test_r03_stale_checkpoint_cannot_derive_or_read) ... ok
ORACLE test_r03_stale_checkpoint_cannot_derive_or_read PASS entered 1 denied 0 relative_write 2
test_r04_same_bytes_reselection_rejects_old_identity (test_classic_artifact_provenance.ClassicProvenance.test_r04_same_bytes_reselection_rejects_old_identity) ... ok
ORACLE test_r04_same_bytes_reselection_rejects_old_identity PASS entered 1 denied 0 relative_write 3
test_r05_changed_or_replaced_primary_refuses_report (test_classic_artifact_provenance.ClassicProvenance.test_r05_changed_or_replaced_primary_refuses_report) ... ok
ORACLE test_r05_changed_or_replaced_primary_refuses_report PASS entered 1 denied 0 relative_write 2
test_r06_legacy_failed_uncertain_or_unselected_refuse (test_classic_artifact_provenance.ClassicProvenance.test_r06_legacy_failed_uncertain_or_unselected_refuse) ... ok
ORACLE test_r06_legacy_failed_uncertain_or_unselected_refuse PASS entered 1 denied 0 relative_write 3
test_r07_graph_order_duplicate_cycle_and_report_cap (test_classic_artifact_provenance.ClassicProvenance.test_r07_graph_order_duplicate_cycle_and_report_cap) ... ok
ORACLE test_r07_graph_order_duplicate_cycle_and_report_cap PASS entered 1 denied 0 relative_write 2
test_r08_manual_and_dataset_not_derived_source (test_classic_artifact_provenance.ClassicProvenance.test_r08_manual_and_dataset_not_derived_source) ... ok
ORACLE test_r08_manual_and_dataset_not_derived_source PASS entered 1 denied 0 relative_write 4
test_r09_list_detail_download_share_virtual_identity (test_classic_artifact_provenance.ClassicProvenance.test_r09_list_detail_download_share_virtual_identity) ... ok
ORACLE test_r09_list_detail_download_share_virtual_identity PASS entered 1 denied 0 relative_write 3
test_r10_no_new_effect_receipt_or_report_file (test_classic_artifact_provenance.ClassicProvenance.test_r10_no_new_effect_receipt_or_report_file) ... ok
ORACLE test_r10_no_new_effect_receipt_or_report_file PASS entered 1 denied 0 relative_write 2
test_v01_pass_real_flow (test_classic_artifact_provenance.ClassicProvenance.test_v01_pass_real_flow) ... ok
ORACLE test_v01_pass_real_flow PASS entered 1 denied 0 relative_write 3
test_v02_revise_read_only (test_classic_artifact_provenance.ClassicProvenance.test_v02_revise_read_only) ... ok
ORACLE test_v02_revise_read_only PASS entered 1 denied 0 relative_write 3
test_v07_stale_uncertain_and_drift (test_classic_artifact_provenance.ClassicProvenance.test_v07_stale_uncertain_and_drift) ... ok
ORACLE test_v07_stale_uncertain_and_drift PASS entered 1 denied 0 relative_write 3

======================================================================
ERROR: test_a03_unselected_new_attempt_denies_old (test_classic_artifact_provenance.ClassicProvenance.test_a03_unselected_new_attempt_denies_old)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/tmp/nz217.KcmVQtiO/source/tests/test_classic_artifact_provenance.py", line 789, in test_a03_unselected_new_attempt_denies_old
    self.assertFalse(self.receipt(dict(a,classic_attempt=first.attempt),first)['superseded'])
                     ~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/tmp/nz217.KcmVQtiO/source/tests/test_classic_artifact_provenance.py", line 90, in receipt
    return auth.control().classic_result_receipt(self.mid,t,leaf.execution_id,**kw)
           ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/tmp/nz217.KcmVQtiO/source/security_control.py", line 1114, in classic_result_receipt
    raise SecurityDenied("classic_result_unconfirmed") from None
security_control.SecurityDenied: classic_result_unconfirmed

----------------------------------------------------------------------
Ran 28 tests in 78.730s

FAILED (errors=1)
METHODS 28 PASS 27 FAIL 0 ERROR 1 SKIP 0
BODIES_ENTERED 28 ['test_int01_paired_projection', 'test_a01_stable_handle_exact_bytes_and_safe_name_single_capture', 'test_a02_same_bytes_reselection_changes_identity', 'test_a03_unselected_new_attempt_denies_old', 'test_a04_changed_bytes_and_replacement_identity', 'test_a05_unknown_cross_mission_and_ambiguous_handles', 'test_a06_raw_path_and_wrong_version_no_fallback', 'test_a07_derived_handle_current_snapshot_and_stale_denial', 'test_b13_legacy_manual_dataset_not_output', 'test_b14_qualified_dependencies_download_and_report_hold', 'test_b16_selection_cannot_be_forged_in_checkpoint', 'test_b17_revise_without_selection_no_dependency_reopen_or_dispatch', 'test_c03_public_projection_no_internal_feedback_or_arbitrary_output', 'test_d01_persisted_uncertain_blocks_transitive_consumption', 'test_i07_public_download_ui', 'test_r01_all_selected_report_and_terminal_runner', 'test_r02_determinism_exact_bytes_and_provenance', 'test_r03_stale_checkpoint_cannot_derive_or_read', 'test_r04_same_bytes_reselection_rejects_old_identity', 'test_r05_changed_or_replaced_primary_refuses_report', 'test_r06_legacy_failed_uncertain_or_unselected_refuse', 'test_r07_graph_order_duplicate_cycle_and_report_cap', 'test_r08_manual_and_dataset_not_derived_source', 'test_r09_list_detail_download_share_virtual_identity', 'test_r10_no_new_effect_receipt_or_report_file', 'test_v01_pass_real_flow', 'test_v02_revise_read_only', 'test_v07_stale_uncertain_and_drift']
FORBIDDEN_AUDIT_ATTEMPTS 1 [('test_a03_unselected_new_attempt_denies_old', 'unbound_relative_open')]
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
```

### Node output (exit 0; syntax exit 0)

```text
FOCUSED_UI PASS exact renderer, safe text/name, handle-only encoded URL, raw/invalid version/name refused
NODE_FORBIDDEN_ATTEMPTS 0 []
```

### Full corrected A03 output (exit 0)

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
COLLECTED 1
test_a03_unselected_new_attempt_denies_old (test_classic_artifact_provenance.ClassicProvenance.test_a03_unselected_new_attempt_denies_old) ... ok
ORACLE test_a03_unselected_new_attempt_denies_old PASS entered 1 denied 0 relative_write 2

----------------------------------------------------------------------
Ran 1 test in 1.325s

OK
METHODS 1 PASS 1 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 1 ['test_a03_unselected_new_attempt_denies_old']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
```

### Only post-campaign change (test-only A03)

```diff
--- first
+++ final
@@ -784,9 +784,14 @@
 
     def test_a03_unselected_new_attempt_denies_old(self):
         a,b=self.m['tasks'];first=self.leaf(a);self.select(a,first)
-        old=self._public_handle();self._nz132_new_attempt(a)
-        self.leaf(a,'unselected')
-        self.assertFalse(self.receipt(dict(a,classic_attempt=first.attempt),first)['superseded'])
+        old=self._public_handle();previous=deepcopy(a)
+        self._nz132_new_attempt(a)
+        # New checkpoint alone denies old handle even before reserve supersedes it.
+        self.assertFalse(self.receipt(previous,first)['superseded'])
+        self.deny(lambda:self.e.read_public_artifact(self.mid,old))
+        pending=self.leaf(a,'unselected')
+        self.assertFalse(self.receipt(a,pending,selected=False)['selected'])
+        self.deny(lambda:self.receipt(previous,first))
         self.deny(lambda:self.e.read_public_artifact(self.mid,old))
         self.assertIsNone(self.e.public_mission(self.e.get(self.mid))['tasks'][0]['artifact'])
 
```

### Reproducible selector modifications (original guard unchanged)

```diff
--- tests/nz214_int_campaign.py
+++ campaign.py
@@ -339,12 +339,13 @@
 blocked.clear()
 current="import_and_collect"
 import test_hardening_integration as test
+import test_classic_artifact_provenance as classic
 entered=[]
 
-
 def profile(frame,event,arg):
-    if (event=="call" and frame.f_code.co_filename==str(work/"tests/test_hardening_integration.py")
-            and frame.f_code.co_name.startswith("test_int")):
+    if (event=="call" and frame.f_code.co_filename in
+        (str(work/"tests/test_hardening_integration.py"),str(work/"tests/test_classic_artifact_provenance.py"))
+            and frame.f_code.co_name.startswith("test_")):
         entered.append(frame.f_code.co_name)
 
 
@@ -366,10 +367,12 @@
         super().stopTest(test)
 
 
-suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.HardeningIntegration)
+names=['test_a01_stable_handle_exact_bytes_and_safe_name_single_capture', 'test_a02_same_bytes_reselection_changes_identity', 'test_a03_unselected_new_attempt_denies_old', 'test_a04_changed_bytes_and_replacement_identity', 'test_a05_unknown_cross_mission_and_ambiguous_handles', 'test_a06_raw_path_and_wrong_version_no_fallback', 'test_a07_derived_handle_current_snapshot_and_stale_denial', 'test_b13_legacy_manual_dataset_not_output', 'test_b14_qualified_dependencies_download_and_report_hold', 'test_b16_selection_cannot_be_forged_in_checkpoint', 'test_b17_revise_without_selection_no_dependency_reopen_or_dispatch', 'test_c03_public_projection_no_internal_feedback_or_arbitrary_output', 'test_d01_persisted_uncertain_blocks_transitive_consumption', 'test_i07_public_download_ui', 'test_r01_all_selected_report_and_terminal_runner', 'test_r02_determinism_exact_bytes_and_provenance', 'test_r03_stale_checkpoint_cannot_derive_or_read', 'test_r04_same_bytes_reselection_rejects_old_identity', 'test_r05_changed_or_replaced_primary_refuses_report', 'test_r06_legacy_failed_uncertain_or_unselected_refuse', 'test_r07_graph_order_duplicate_cycle_and_report_cap', 'test_r08_manual_and_dataset_not_derived_source', 'test_r09_list_detail_download_share_virtual_identity', 'test_r10_no_new_effect_receipt_or_report_file', 'test_v01_pass_real_flow', 'test_v02_revise_read_only', 'test_v07_stale_uncertain_and_drift']
+suite=unittest.TestSuite([test.HardeningIntegration("test_int01_paired_projection")]+
+                        [classic.ClassicProvenance(n) for n in names])
 print("PYTHON",sys.version.replace("\n"," "),flush=True)
 print("COLLECTED",suite.countTestCases(),flush=True)
-if suite.countTestCases()!=7 or blocked:
+if suite.countTestCases()!=28 or blocked:
     raise SystemExit("pre-campaign collection/guard mismatch")
 sys.setprofile(profile)
 try:
@@ -383,8 +386,6 @@
 print("FORBIDDEN_AUDIT_ATTEMPTS",len(blocked),blocked)
 print("EXACT_CALL_CONTEXT_CLEARED",permit.get() is None)
 print("PRIVATE_TMP_REMAINING",len(list(private.iterdir())))
-print("INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION",
-      "PASS" if result.wasSuccessful() and not blocked and entered.count("test_int04_stop_in_callback")==1 else "NOT_QUALIFIED")
-raise SystemExit(0 if result.wasSuccessful() and len(entered)==7 and len(set(entered))==7
+raise SystemExit(0 if result.wasSuccessful() and len(entered)==28 and len(set(entered))==28
                  and not blocked and not result.skipped and permit.get() is None
                  and not list(private.iterdir()) else 1)
```


```diff
--- tests/nz214_int_campaign.py
+++ campaign-a03.py
@@ -339,12 +339,13 @@
 blocked.clear()
 current="import_and_collect"
 import test_hardening_integration as test
+import test_classic_artifact_provenance as classic
 entered=[]
 
-
 def profile(frame,event,arg):
-    if (event=="call" and frame.f_code.co_filename==str(work/"tests/test_hardening_integration.py")
-            and frame.f_code.co_name.startswith("test_int")):
+    if (event=="call" and frame.f_code.co_filename in
+        (str(work/"tests/test_hardening_integration.py"),str(work/"tests/test_classic_artifact_provenance.py"))
+            and frame.f_code.co_name.startswith("test_")):
         entered.append(frame.f_code.co_name)
 
 
@@ -366,10 +367,10 @@
         super().stopTest(test)
 
 
-suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.HardeningIntegration)
+suite=unittest.TestSuite([classic.ClassicProvenance("test_a03_unselected_new_attempt_denies_old")])
 print("PYTHON",sys.version.replace("\n"," "),flush=True)
 print("COLLECTED",suite.countTestCases(),flush=True)
-if suite.countTestCases()!=7 or blocked:
+if suite.countTestCases()!=1 or blocked:
     raise SystemExit("pre-campaign collection/guard mismatch")
 sys.setprofile(profile)
 try:
@@ -383,8 +384,6 @@
 print("FORBIDDEN_AUDIT_ATTEMPTS",len(blocked),blocked)
 print("EXACT_CALL_CONTEXT_CLEARED",permit.get() is None)
 print("PRIVATE_TMP_REMAINING",len(list(private.iterdir())))
-print("INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION",
-      "PASS" if result.wasSuccessful() and not blocked and entered.count("test_int04_stop_in_callback")==1 else "NOT_QUALIFIED")
-raise SystemExit(0 if result.wasSuccessful() and len(entered)==7 and len(set(entered))==7
+raise SystemExit(0 if result.wasSuccessful() and len(entered)==1 and len(set(entered))==1
                  and not blocked and not result.skipped and permit.get() is None
                  and not list(private.iterdir()) else 1)
```

### Exact focused VM script

```javascript
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const src=fs.readFileSync('static/ui.js','utf8');
const el=src.split('\n').find(line=>line.startsWith('function el('));
const render=src.split('\n').find(line=>line.startsWith('async function render('));
assert(el && render);
const valid='artifact-v1-'+'a'.repeat(64),badName='artifact-v1-'+'b'.repeat(64);
const raw='classic-results/a/attempt/execution/result.md';
const nodes=new Map(),downloads=[];
function node(tag){return {tag,children:[],style:{},textContent:'',append(...xs){this.children.push(...xs)},replaceChildren(){this.children=[]}}}
const $=id=>{if(!nodes.has(id))nodes.set(id,node(id));return nodes.get(id)};
const m={id:'fixture',goal:'goal',mode:'live',status:'done',models:[],tasks:[],events:[],
  artifacts:[valid,raw,badName,'artifact-v2-'+'c'.repeat(64)],
  artifact_names:{[valid]:'result.md',[raw]:'result.md',[badName]:'<img onerror=bad>', ['artifact-v2-'+'c'.repeat(64)]:'result.md'}};
const ctx=vm.createContext({document:{createElement:node},$,api:async()=>m,selected:'fixture',
  activeMission:null,configMission:null,identity:{agent:'test'},shortTitle:()=> 'fixture',labels:{},
  downloadFile:async (...args)=>downloads.push(args),err:err=>{throw err},encodeURIComponent});
(async()=>{
  await vm.runInContext(el+'\n'+render+'\nrender("fixture")',ctx);
  const links=$('files').children.flatMap(n=>n.children).filter(n=>n.tag==='a');
  assert.equal(links.length,1);assert.equal(links[0].textContent,'result.md');
  let prevented=false;links[0].onclick({preventDefault(){prevented=true}});
  assert(prevented);assert.deepEqual(downloads,[['/api/missions/fixture/files/'+valid,'result.md']]);
  console.log('FOCUSED_UI PASS exact renderer, safe text/name, handle-only encoded URL, raw/invalid version/name refused');
})().catch(err=>{console.error(err);process.exitCode=1;});
```

### Staged Git blob manifest (base vs final)

```json
{
  "app.py": {
    "base": "04d4e3c4ed219967d251cc63d066921006eb2a91",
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
    "base": "3c0d04417a6d7d7961ca8b8543b41a9cbbd01de3",
    "candidate": "32c384f54310572fd444a4a5ab2120c7a0476045"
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
    "base": "ce11e0755341166730ad4385883d8051106b92c4",
    "candidate": "ce11e0755341166730ad4385883d8051106b92c4"
  },
  "static/index.html": {
    "base": "677f3671ea78c3db95b3eadc3329b4341b2cc483",
    "candidate": "677f3671ea78c3db95b3eadc3329b4341b2cc483"
  },
  "static/ui.js": {
    "base": "6aa5e72a222ac662a8f5b4ceb28259cbfea3554e",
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
    "base": "66ec9cd1ab48b4ab171a9faf3dda61ceb084e293",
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
    "base": "d9fcb894d593b637926cfdf73c60994b41224fe9",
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

### Campaign 1 SHA-256 pre (post identical 46/46)

```json
{
  "campaign.py": "287efd481a2a01d9ed468427f173561c7d7a7585db29386ba384f1d63abd7e0a",
  "focused-ui.js": "24711b6613e528017ccbe907ae6cdeb88c5e942bf99aa65161b9f56c2e9edfdc",
  "node-guard.js": "742b82f02df909e9b862b6117c9ce999ea5ef06b88aa8221356cf5efcdf606b3",
  "source/app.py": "4af288b9d26c068af22f975a00aea63445181ca83f7861523f8c74af35ea22f2",
  "source/autonomous_engine.py": "80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88",
  "source/autonomous_tools.py": "6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac",
  "source/capacity.py": "bb48ece50d55cb01dd6bae20ad1a7857311949914188c5080eb5fca9680b278e",
  "source/cle_budget.py": "cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2",
  "source/engine.py": "65326cb1cacbf95b4dcc1b9ff07a72665fe0f7c3404e77486c162e33da3a3cd4",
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
  "source/security_state.py": "8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c",
  "source/static/index.html": "83197a5d33841dddd015a61b26f2ea3b64cb786f2b5373c638dfa582af926fa9",
  "source/static/ui.js": "2361a2e2de53d62dc1216741a8eef5452009a6f8fcb3196665d00432cc720c53",
  "source/stop_signal.py": "e38d2d286f2072bf2f259a377040135ae4128a148133d7edae6fc9b93dc7914b",
  "source/storage_paths.py": "b5493d64c0763b064b46a7bdcd4a85cb823f000b19fdbaead214b3b3d8f75741",
  "source/tests/nz214_int_campaign.py": "4aac65a195a5a57b574ae0ca30bf85570efaf66587efe6857cf485438a8eb503",
  "source/tests/test_artifact_provenance.py": "3b303753657e4e661d4a4ce4c9355c363f74c1900157ab30b39547dba2dbede8",
  "source/tests/test_classic_advisor_consent.py": "6a7ed53d8c8beb3e4c393b5844d26f4aaa55bf8b42edb8ed897aaf080e1ef39b",
  "source/tests/test_classic_artifact_provenance.py": "611338c21f412c750f1535a5ffaa55ff7e83acd670dfc2d3368ed589d013a7f6",
  "source/tests/test_crossref_disclosure.py": "9b173ceecf42cda3715b8803969c8b727fb7e8449043bb798ee8d9cd729ca6f9",
  "source/tests/test_engineering_publication_contract.py": "3ab65c2b11b478893850ff6978f9b3d24da301ac9955b9e03ef535a85b541489",
  "source/tests/test_hardening_integration.py": "a423af4319ebaddfe6260764dfd02f5ba24a26f3d9d40de3af0d91abaf5425d8",
  "source/tests/test_hardening_integration_ui.js": "7be7ef008e759f795a67ed0525279e2166969af1338a1d51a0681a87aaaa09d8",
  "source/tests/test_nz119_review_coverage.py": "497a905924fe2c6732148fdce5e4ef7730b2a69edc5e34c01e435859ba9928ed",
  "source/tests/test_operator_pairing.py": "9cbfbdb048e2ba9af0f1f5886b21fe42337cc9e7cf795452a46a07848e6ef726",
  "source/tests/test_operator_pairing_ui.js": "23650dd4efef11871450d5326b0dec649b4cb79332257b5c3653b5582e105743",
  "source/tests/test_secure_http_common_completeness.py": "a0425b8073ab5dc4d994ad7cd1c5926c564de02b393934ed1f2d25d5efe20137",
  "source/tests/test_stop_admission.py": "bc26e3ee1e5570ab6dc1ded3a6069c6f1c0ae441cd479d0162837d9fea13e448",
  "source/tests/test_stop_status_ui.js": "e9f23283e5a521dbc0d05ea42b156946529e0ed3c0c7daeb42eb4ee899c0b2c9",
  "source/tool_ecosystem.py": "e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e"
}
```

### Final campaign 2 SHA-256 pre (post identical 47/47)

```json
{
  "campaign-a03.py": "65eb17193fb65e7d0cbf51528758e04fa293d1274786b0ae0aeb9ff7d59ae9ef",
  "campaign.py": "287efd481a2a01d9ed468427f173561c7d7a7585db29386ba384f1d63abd7e0a",
  "focused-ui.js": "24711b6613e528017ccbe907ae6cdeb88c5e942bf99aa65161b9f56c2e9edfdc",
  "node-guard.js": "742b82f02df909e9b862b6117c9ce999ea5ef06b88aa8221356cf5efcdf606b3",
  "source/app.py": "4af288b9d26c068af22f975a00aea63445181ca83f7861523f8c74af35ea22f2",
  "source/autonomous_engine.py": "80da92ecba0f884a35c44545c11899eac5dd864e715bd3c95e48beeea4c55b88",
  "source/autonomous_tools.py": "6f53eb768e333846b31e1509c1a0c172b0d75023df543974c889e709380789ac",
  "source/capacity.py": "bb48ece50d55cb01dd6bae20ad1a7857311949914188c5080eb5fca9680b278e",
  "source/cle_budget.py": "cdb3e9f6fa9606bf286f63ae7efd16914bd0eae37f2241809ac58421bb9b13d2",
  "source/engine.py": "65326cb1cacbf95b4dcc1b9ff07a72665fe0f7c3404e77486c162e33da3a3cd4",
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
  "source/security_state.py": "8cd2b33d97c6ebdc5819bafdfda9c39b47daacbadd5dd09e62c33b884aaa9d8c",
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
  "source/tests/test_operator_pairing.py": "9cbfbdb048e2ba9af0f1f5886b21fe42337cc9e7cf795452a46a07848e6ef726",
  "source/tests/test_operator_pairing_ui.js": "23650dd4efef11871450d5326b0dec649b4cb79332257b5c3653b5582e105743",
  "source/tests/test_secure_http_common_completeness.py": "a0425b8073ab5dc4d994ad7cd1c5926c564de02b393934ed1f2d25d5efe20137",
  "source/tests/test_stop_admission.py": "bc26e3ee1e5570ab6dc1ded3a6069c6f1c0ae441cd479d0162837d9fea13e448",
  "source/tests/test_stop_status_ui.js": "e9f23283e5a521dbc0d05ea42b156946529e0ed3c0c7daeb42eb4ee899c0b2c9",
  "source/tool_ecosystem.py": "e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e"
}
```

