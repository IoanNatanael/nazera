# NZ-220 / NZ219-F01 — public snapshot read liveness

**Disposition: GO_SCOPED_SYNTHETIC_READ_RESERVATION_REMOVED / HOLD_BOUNDED_STOP_PERSISTENCE.** Exact parent 76f7b39fa4929785613a59d0a37d7f1d026f6bf9, tree b59e525b4492fe0017ca184b3493c62c8a27d622. Candidate candidate/nz220-classic-public-read-liveness. This is a conservative correction for the extra writer reservation, not a physical liveness guarantee or deployment approval. H03-F01/R3-B/native/physical stay HOLD. Learning OFF, Restricted, Free-only.

## Root cause and actual paths

NZ217 engine.conn L27–35 uses security_state.connect(timeout=20), which opens rw/rwc and validates by BEGIN IMMEDIATE then rollback; lazy CREATE TABLE IF NOT EXISTS missions follows. NZ217 public_mission calls _public_artifact_snapshot even for tasks with no qualified output. The snapshot takes a second BEGIN IMMEDIATE across checkpoint, ledger/anchor validation and descriptor reads. GET /api/missions calls all_missions then public_mission for each; detail/files calls get first. Those two inventory reads also called conn. STOP fast ingress execution_authority.request_emergency_stop L333–338 sets only _STOP, returns STOP_REQUESTED and PERSISTENCE_UNCONFIRMED; emergency_stop L340–378 separately writes local marker and takes LAUNCH_GATE + engine.conn + BEGIN IMMEDIATE, joins authority and persists/revokes. SecurityControl.emergency_stop L935–944 changes control/grants/executions. Original unnecessary RESERVED writer locks therefore contend on both ordinary reads and STOP reconciliation. Neither a lock timeout nor a fast latch proves physical process cleanup.

## Minimal correction and why this is not a mechanical BEGIN replacement

- security_state.py adds context-managed read_transaction for an existing non-symlink store only, SQLite URI mode=ro and verified PRAGMA query_only=ON, 0.1s SQLite busy timeout. It explicitly begins a read transaction, checks actual rollback journal mode DELETE (no mode change, no WAL or other mode assumption/fallback), runs the exact existing validate(db,path) and assigns HostConnection's _before/_checked only after validation. A read with absent anchor but no security ledger can serve inventory, as old validate did; actual result receipt requires non-None anchored _before through unchanged SecurityControl._result_host_transaction L955–960. Permissions are SQLite read-only, not a new unanchored connection or an alternative authority. No write path, schema install/CREATE or anchor publication. Every exit validates the same snapshot/anchor again before allowing return; if a writer has published the precommit anchor already, mismatch is DENY. Rollback then close in finally, no commit. Query-only plus mode=ro prevents accidental DB mutation; same trusted code/owner and anchor integrity threat model, not resistance to hostile same-UID/host races. Existing security_state.connect, validate, snapshot, write_anchor and HostConnection writer behavior unchanged.
- engine.get/all_missions now use the same anchored read context; inventory on truly absent DB+anchor returns empty without creation (missing with existing anchor denied). Existing autonomous-only DB without missions table yields empty inventory after anchor validation, no DDL; startup writer/recovery remains unchanged. This matters because detail/list download routes invoke get/all_missions before projection. Internal raw checkpoint access remains raw, but read callers can now fail closed promptly on lock contention/mode/anchor mismatch rather than wait 20s; full internal caller regression NOT_RUN. No automatic retry.
- _public_artifact_snapshot now uses a single checked read transaction spanning the exact checkpoint, existing SecurityControl.in_transaction(install=False), selected receipts, DAG, descriptor snapshots and derived report cache. No output/input-only tasks returns empty after validated checkpoint without ledger join or workspace path creation. Positive flow retains every canonical handle field, source closure, stale selection, collision and exact-byte rule; no reopen, same snapshot. Marker revalidation may deny otherwise valid bytes when writer's precommit anchor is in flight. A caller sees no positive view / refused download; never substitute unverified or stale output. No public UI, auth, authority, STOP, schema, receipts, journal policy or cap changes.
- In actual DELETE rollback journal, a reader holds SHARED while a writer can reserve and write its rollback journal; its final COMMIT must wait for the readers. The existing anchor is published before commit: the reader's end validation denies old bytes against new anchor, releasing its lock, then writer can commit. Still may block persistence when artifact IO, SQL scan, anchor hashing or an OS call hangs, or many readers contend. Busy timeout 100 ms bounds only SQLite lock waits in this new read connection, not full acquisition/hash/IO or physical liveness. No claim SQLite guarantees deadline, fairness, no automatic dispatch of already admitted effect, or joint filesystem/DB immunity. Broader short-read protocol/snapshot redesign requires separate authority, independent review and no weakening of current selected bytes; not implemented. Actual Windows/native/production journal mode and load NOT_RUN.

## Qualification

Exact 43 Git blobs matched byte-for-byte before edits; source delta engine.py and security_state.py, new tests/test_nz220_public_read_liveness.py, plus this report. 41 staged base files unchanged, including original classic, INT, authority, STOP and security tests. One campaign 14 distinct entered/14 PASS, 0 FAIL/ERROR/SKIP, 26.844s EXIT0: A01–A07 + R09 + INT01 (A08 exact paired download/rotation) 9 historical bodies unchanged; L01–L05 new 5. No other INT rerun, no retry. Exact 45/45 SHA256 pre/post. Original NZ214 descriptor guard + 13 expected negative cases and positive benign descriptor operations; scope only changed selector/profile/count, zero unexpected forbidden audit attempts, private temp empty, no real external effects. Python 3.13.5 Linux isolated, real private SQLite and synthetic artifact effects, no network/credential/server/provider/native/PC/Codex/CI/M130/WSL/WSB/main/merge/deployment.

Measured monotonic timeline and actual journal mode (single controlled observation, not SLA):
- L01 held actual reserved writer, unchanged NZ217 security_state.connect timeout=0 comparison refused SQLITE_BUSY in 1.277728 ms; new actual list/get/no-output projection succeeded while same reservation held, 19.660477 ms. This compares exact original connector lock behavior, **not** an observed 20-second baseline delay or full old route measurement.
- L02 actual query_only=1, mode=ro and DELETE, CREATE/UPDATE denied, DB and anchor byte hashes invariant, no new DB when missing. L03 positive snapshot during held RESERVED writer, same handle and exact bytes from one read per call; stale checkpoint/handle rejected.
- L04 deterministic Event barrier holds real positive projection; second private SQLite BEGIN IMMEDIATE reserved and released in 0.790383 ms. Fast STOP latch executed while held, with conn/connect mocked to fail if touched, 0.101433 ms, STOP_REQUESTED/PERSISTENCE_UNCONFIRMED. Actual unchanged emergency_stop reconciliation published real private marker and precommit anchor; bounded observer verified reader still held, writer/STOP_COMPLETE not done. Released explicitly (no arbitrary sleep); read rejected by anchor revalidation (SecurityDenied), 7.979886 ms from release to reader completion. Writer returned PERSISTENCE_RECORDED after 18.059444 ms from release, DB stopped=1, no new reservation/dispatch/callback after STOP. Both worker threads joined with bounded waits, no runtime process/callback. Demonstrates the shared reader can still delay commit even though it doesn't reserve a writer; no claim latch implies persistence or that persistence is bounded. Timings are fixture measurements only.
- L05 read failure, mismatched anchor, missing DB with anchor, no recreation; restored only dedicated synthetic fixture bytes after negative checks, positive read verified. Existing R09 and A01–A07/INT01 demonstrate unchanged canonical handle, exact authorization, conflict/stale/unknown/changed/ambiguous/refused raw route.

### Reproduce

Stage exact manifest files under private source directory and separate owner-only TMPDIR. Apply runner-only patch below to base tests/nz214_int_campaign.py (unchanged actual guard), save outside source as campaign.py. From source:

```sh
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME="$PRIVATE" TMPDIR="$PRIVATE" /usr/bin/python3 -I -S -B "$BASE/campaign.py"
```

### Full actual output (EXIT0)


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
SELECTED ['test_a01_stable_handle_exact_bytes_and_safe_name_single_capture', 'test_a02_same_bytes_reselection_changes_identity', 'test_a03_unselected_new_attempt_denies_old', 'test_a04_changed_bytes_and_replacement_identity', 'test_a05_unknown_cross_mission_and_ambiguous_handles', 'test_a06_raw_path_and_wrong_version_no_fallback', 'test_a07_derived_handle_current_snapshot_and_stale_denial', 'test_r09_list_detail_download_share_virtual_identity']
PYTHON 3.13.5 (main, Aug 10 2026, 12:06:59) [GCC 14.2.0]
COLLECTED 14
test_int01_paired_projection (test_hardening_integration.HardeningIntegration.test_int01_paired_projection) ... ok
ORACLE test_int01_paired_projection PASS entered 1 denied 0 relative_write 1
test_a01_stable_handle_exact_bytes_and_safe_name_single_capture (test_classic_artifact_provenance.ClassicProvenance.test_a01_stable_handle_exact_bytes_and_safe_name_single_capture) ... ok
ORACLE test_a01_stable_handle_exact_bytes_and_safe_name_single_capture PASS entered 1 denied 0 relative_write 1
test_a02_same_bytes_reselection_changes_identity (test_classic_artifact_provenance.ClassicProvenance.test_a02_same_bytes_reselection_changes_identity) ... ok
ORACLE test_a02_same_bytes_reselection_changes_identity PASS entered 1 denied 0 relative_write 2
test_a03_unselected_new_attempt_denies_old (test_classic_artifact_provenance.ClassicProvenance.test_a03_unselected_new_attempt_denies_old) ... ok
ORACLE test_a03_unselected_new_attempt_denies_old PASS entered 1 denied 0 relative_write 2
test_a04_changed_bytes_and_replacement_identity (test_classic_artifact_provenance.ClassicProvenance.test_a04_changed_bytes_and_replacement_identity) ... ok
ORACLE test_a04_changed_bytes_and_replacement_identity PASS entered 1 denied 0 relative_write 1
test_a05_unknown_cross_mission_and_ambiguous_handles (test_classic_artifact_provenance.ClassicProvenance.test_a05_unknown_cross_mission_and_ambiguous_handles) ... ok
ORACLE test_a05_unknown_cross_mission_and_ambiguous_handles PASS entered 1 denied 0 relative_write 3
test_a06_raw_path_and_wrong_version_no_fallback (test_classic_artifact_provenance.ClassicProvenance.test_a06_raw_path_and_wrong_version_no_fallback) ... ok
ORACLE test_a06_raw_path_and_wrong_version_no_fallback PASS entered 1 denied 0 relative_write 1
test_a07_derived_handle_current_snapshot_and_stale_denial (test_classic_artifact_provenance.ClassicProvenance.test_a07_derived_handle_current_snapshot_and_stale_denial) ... ok
ORACLE test_a07_derived_handle_current_snapshot_and_stale_denial PASS entered 1 denied 0 relative_write 3
test_r09_list_detail_download_share_virtual_identity (test_classic_artifact_provenance.ClassicProvenance.test_r09_list_detail_download_share_virtual_identity) ... ok
ORACLE test_r09_list_detail_download_share_virtual_identity PASS entered 1 denied 0 relative_write 3
test_l01_reserved_writer_no_results_inventory_and_projection (test_nz220_public_read_liveness.PublicReadLiveness.test_l01_reserved_writer_no_results_inventory_and_projection) ... L01 journal=delete reserved writer held; original connect BUSY ns 1277728 candidate list/get/projection ns 19660477
ok
ORACLE test_l01_reserved_writer_no_results_inventory_and_projection PASS entered 1 denied 0 relative_write 0
test_l02_anchored_query_only_no_writes_or_creation (test_nz220_public_read_liveness.PublicReadLiveness.test_l02_anchored_query_only_no_writes_or_creation) ... ok
ORACLE test_l02_anchored_query_only_no_writes_or_creation PASS entered 1 denied 0 relative_write 0
test_l03_positive_projection_with_reserved_writer_and_single_capture (test_nz220_public_read_liveness.PublicReadLiveness.test_l03_positive_projection_with_reserved_writer_and_single_capture) ... ok
ORACLE test_l03_positive_projection_with_reserved_writer_and_single_capture PASS entered 1 denied 0 relative_write 1
test_l04_held_positive_reader_stop_latch_and_persistence (test_nz220_public_read_liveness.PublicReadLiveness.test_l04_held_positive_reader_stop_latch_and_persistence) ... L04 monotonic ns {'held': 296613045816, 'reserved_probe_ns': 790383, 'latch_start': 296617258277, 'latch_end': 296617359710, 'anchor_precommit': 296620797612, 'observed_pending': 296621306936, 'release': 296621307857, 'reader_end': 296629287743, 'writer_end': 296639367301} latch_ns 101433 post_release_persist_ns 18059444
ok
ORACLE test_l04_held_positive_reader_stop_latch_and_persistence PASS entered 1 denied 0 relative_write 1
test_l05_read_error_missing_stale_anchor_fail_closed (test_nz220_public_read_liveness.PublicReadLiveness.test_l05_read_error_missing_stale_anchor_fail_closed) ... ok
ORACLE test_l05_read_error_missing_stale_anchor_fail_closed PASS entered 1 denied 0 relative_write 1

----------------------------------------------------------------------
Ran 14 tests in 26.844s

OK
METHODS 14 PASS 14 FAIL 0 ERROR 0 SKIP 0
BODIES_ENTERED 14 ['test_int01_paired_projection', 'test_a01_stable_handle_exact_bytes_and_safe_name_single_capture', 'test_a02_same_bytes_reselection_changes_identity', 'test_a03_unselected_new_attempt_denies_old', 'test_a04_changed_bytes_and_replacement_identity', 'test_a05_unknown_cross_mission_and_ambiguous_handles', 'test_a06_raw_path_and_wrong_version_no_fallback', 'test_a07_derived_handle_current_snapshot_and_stale_denial', 'test_r09_list_detail_download_share_virtual_identity', 'test_l01_reserved_writer_no_results_inventory_and_projection', 'test_l02_anchored_query_only_no_writes_or_creation', 'test_l03_positive_projection_with_reserved_writer_and_single_capture', 'test_l04_held_positive_reader_stop_latch_and_persistence', 'test_l05_read_error_missing_stale_anchor_fail_closed']
FORBIDDEN_AUDIT_ATTEMPTS 0 []
EXACT_CALL_CONTEXT_CLEARED True
PRIVATE_TMP_REMAINING 0
```

PRE_POST_MATCH 45 45; HASH_EXIT=0.

### Exact runner-only selector/profiler diff


```diff
--- tests/nz214_int_campaign.py
+++ campaign.py
@@ -338,13 +338,16 @@
     raise
 blocked.clear()
 current="import_and_collect"
-import test_hardening_integration as test
+import test_hardening_integration as integration
+import test_classic_artifact_provenance as classic
+import test_nz220_public_read_liveness as liveness
 entered=[]
 
-
 def profile(frame,event,arg):
-    if (event=="call" and frame.f_code.co_filename==str(work/"tests/test_hardening_integration.py")
-            and frame.f_code.co_name.startswith("test_int")):
+    if (event=="call" and frame.f_code.co_filename in
+        (str(work/"tests/test_hardening_integration.py"),str(work/"tests/test_classic_artifact_provenance.py"),
+         str(work/"tests/test_nz220_public_read_liveness.py"))
+            and frame.f_code.co_name.startswith("test_")):
         entered.append(frame.f_code.co_name)
 
 
@@ -366,10 +369,14 @@
         super().stopTest(test)
 
 
-suite=unittest.defaultTestLoader.loadTestsFromTestCase(test.HardeningIntegration)
+names=[n for n in dir(classic.ClassicProvenance) if n.startswith(("test_a0","test_r09"))]
+suite=unittest.TestSuite([integration.HardeningIntegration("test_int01_paired_projection")]
+    + [classic.ClassicProvenance(n) for n in names]
+    + list(unittest.defaultTestLoader.loadTestsFromTestCase(liveness.PublicReadLiveness)))
+print("SELECTED",names,flush=True)
 print("PYTHON",sys.version.replace("\n"," "),flush=True)
 print("COLLECTED",suite.countTestCases(),flush=True)
-if suite.countTestCases()!=7 or blocked:
+if suite.countTestCases()!=14 or blocked:
     raise SystemExit("pre-campaign collection/guard mismatch")
 sys.setprofile(profile)
 try:
@@ -383,8 +390,6 @@
 print("FORBIDDEN_AUDIT_ATTEMPTS",len(blocked),blocked)
 print("EXACT_CALL_CONTEXT_CLEARED",permit.get() is None)
 print("PRIVATE_TMP_REMAINING",len(list(private.iterdir())))
-print("INT04_CALLBACK_ONCE_ORIGINAL_ASSERTION",
-      "PASS" if result.wasSuccessful() and not blocked and entered.count("test_int04_stop_in_callback")==1 else "NOT_QUALIFIED")
-raise SystemExit(0 if result.wasSuccessful() and len(entered)==7 and len(set(entered))==7
+raise SystemExit(0 if result.wasSuccessful() and len(entered)==14 and len(set(entered))==14
                  and not blocked and not result.skipped and permit.get() is None
                  and not list(private.iterdir()) else 1)
```

### Staged Git blob manifest (base vs candidate)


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
    "base": "32c384f54310572fd444a4a5ab2120c7a0476045",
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
    "base": "ce11e0755341166730ad4385883d8051106b92c4",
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
    "base": null,
    "candidate": "2c01d4d6b4dd67acb2a07f2eadaf847e262479d0"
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

### SHA256 pre-run (post identical 45/45; no tested-source edits)


```json
{
  "campaign.py": "b734dc01c9b8f8bf3dca2e6e577b895565e492a90709bf3454f371a2bdd21a6b",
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
  "source/tests/test_operator_pairing.py": "9cbfbdb048e2ba9af0f1f5886b21fe42337cc9e7cf795452a46a07848e6ef726",
  "source/tests/test_operator_pairing_ui.js": "23650dd4efef11871450d5326b0dec649b4cb79332257b5c3653b5582e105743",
  "source/tests/test_secure_http_common_completeness.py": "a0425b8073ab5dc4d994ad7cd1c5926c564de02b393934ed1f2d25d5efe20137",
  "source/tests/test_stop_admission.py": "bc26e3ee1e5570ab6dc1ded3a6069c6f1c0ae441cd479d0162837d9fea13e448",
  "source/tests/test_stop_status_ui.js": "e9f23283e5a521dbc0d05ea42b156946529e0ed3c0c7daeb42eb4ee899c0b2c9",
  "source/tool_ecosystem.py": "e77821f612da90743195d44b41ca5c8d3169dd019cd94bfaacc5af49771faa7e"
}
```

