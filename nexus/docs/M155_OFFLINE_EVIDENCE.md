# M155 — Observed offline evidence

Code commit: 6dbbf02585c76e39178c75cfa28280854589192f
Tree: cb2a051a53b7edb8efcc5988b3cd5fe805d5c0d4
Base: 300f32d3b6c122fb8f55c847a86dd6ad2c8688ab

Environment: Linux 6.18.64 x86_64, Python 3.13.5, Git 2.47.3. Reused the M153 reconstructed source files, exact blob comparison against integrated base. No full checkout, no real provider access, no operator credential inspection, no installation. Provider limits, metadata responses and inference/namespace behavior substituted only in fixtures; actual Git and test subprocesses, SQLite, host policy, askpass and recovery journal exercised. Actual model, namespace, Windows WSL and remote credential scopes not qualified.

## Baseline hang investigation

Against exact integrated-base host source (before M155 changes), ran combined M153 pilot/host, M151 host, M149 engineering/runtime, M147 project/provider/namespace suites with bounded timeout and faulthandler.dump_traceback_later(35,repeat=True). Outer execution tool timed out, but preserved local output later reached:
```text
test_local_success_failure_and_no_change ... Timeout (0:00:35)!
  reader: nexus_opencode_project.py:226
  watch_stop: nexus_opencode_project.py:214
  main: queue.get -> nexus_opencode_project.py:262
  caller: test_m149_engineering.py:152
ok
...
test_independent_jobs_quota_and_restart ... ok
...
Ran 32 tests in 50.565s
OK (skipped=2)
```
Observed ResourceWarning for an unclosed sqlite3.Connection in the combined baseline. The two fixture uses of sqlite3.connect as a context manager did not close the connection. Added contextlib.closing in test_m149_runtime.py and test_m147_provider_workspace.py, not a production ledger change. The original persistent hang was not reproduced: the stack dump captured a worker protocol wait and the run completed. It did not demonstrate SQLite lock or deadlock. No speculative production thread/process change was made. Outer command exit code not captured.

## New focused suite

```text
python -W always::ResourceWarning -m unittest -v test_m155_host
test_actual_429_evidence_cooldown_shared_ledger ... ok
test_billing_revoked_between_preflight_and_send ... ok
test_history_secret_blocks_clone_before_model ... ok
test_paid_unknown_and_scope_denied_without_inference ... ok
test_reuse_setup_and_two_local_jobs_recovery ... ok
Ran 5 tests in 11.018s
OK
EXIT:0
```
Syntax compile all changed Python modules and new tests passed. Earlier four-test revision also passed, superseded by final five-test run. Tests exercise actual setup reuse (same evidence/budget/STOP/key path), generated host-only askpass (fixed host, rejects other host, synthetic token only), offline preflight with zero metadata requests, two independent actual Git clones/tests under built-in policy and mock metadata/model, no write creds/commit/push, historical recovery after expiry/STOP, no replay, linked/unknown billing and wrong project/model denial, explicit metadata authorization and project export revocation, GIT denial, history credential signature denial, 429 persistence and no repeat inference, billing changed between preflight and send.

## Final combined process (same interpreter)

Command:
```bash
timeout 115 python -W always::ResourceWarning -u -c 'import faulthandler,unittest; faulthandler.dump_traceback_later(45,repeat=True); unittest.main(module=None,argv=["unittest","-v","test_m155_host","test_m153_pilot","test_m153_host","test_m151_host","test_m149_engineering","test_m149_runtime","test_m147_project_adapter","test_m147_provider_workspace","test_m147_namespace"])'
```
Preserved final output (qualified class names and ephemeral memory addresses omitted):
```text
test_actual_429_evidence_cooldown_shared_ledger ... ok
test_billing_revoked_between_preflight_and_send ... ok
test_history_secret_blocks_clone_before_model ... ok
test_paid_unknown_and_scope_denied_without_inference ... ok
test_reuse_setup_and_two_local_jobs_recovery ... ok
test_exact_na_zera_sample_and_local_test ... ok
test_corrupted_or_incomplete_journal_never_replayed ... ok
test_setup_check_without_network_or_write_credentials ... ok
test_two_independent_jobs_and_restart_with_expired_provider ... ok
test_free_only_cooldown_stop_and_protected_delivery ... ok
test_native_host_local_and_saved_attempt ... ok
test_text_without_tools_and_shared_quota ... ok
test_label_and_json_contract ... ok
test_bad_ref_path_blob_and_protected_destination ... ok
test_durable_duplicate_and_redacted_evidence ... ok
test_local_success_failure_and_no_change ... ok
test_optional_new_branch_delivery ... ok
test_preflight_cooldown_does_not_launch ... ok
test_two_source_refs_and_exact_file ... ok
test_incomplete_attempt_and_free_only ... ok
test_independent_jobs_quota_and_restart ... Timeout (0:00:45)!
  reader: nexus_opencode_project.py:226
  watch_stop: nexus_opencode_project.py:214
  main: queue.get -> nexus_opencode_project.py:262
  caller: nexus_opencode_runtime.py:189 -> test_m149_runtime.py:88
ok
test_scoped_mirror_refresh_and_unicode_path ... ok
test_cancel_after_launch ... ok
test_no_namespace_does_not_launch ... ok
test_postlaunch_unknown_never_falls_back ... ok
test_protocol_fake_process ... ok
test_scope_and_integrity ... ok
test_scoped_bundle_push_and_readback ... ok
test_stop_preflight ... ok
test_credentials_and_data_policy ... ok
test_free_only_stop_and_model ... ok
test_quota_transaction_and_fixed_endpoint ... ok
test_quota_unavailable_is_typed ... ok
test_clean_full_clone_from_mirror ... ok
test_unknown_clearance_and_base_rejected ... ok
test_actual_namespace_fake_cli ... skipped 'NOT_RUN: bubblewrap unavailable'
test_cancel_namespace_child ... skipped 'NOT_RUN: bubblewrap unavailable'
Ran 37 tests in 57.592s
OK (skipped=2)
```
35 PASS, 2 NOT_RUN, no assertion failures, no ResourceWarning found in final output. The outer execution tool returned timeout before its shell could capture exit code; the combined unittest process output subsequently completed with OK and no test process remained. Thus final unittest result observed, outer process exit not independently captured. Do not conflate diagnostic timeout with an actual deadlock or claim historical root cause fixed.

## Exact exercised local Git blobs

| File relative to nexus | SHA |
|---|---|
| nexus_opencode_host.py | 154be91237e9d66ec9b3cee4e4a3b76bca0163d5 |
| nexus_opencode_policy.py | dd7367b873689648ad19e7e1276253115e5c4eca |
| nexus_opencode_account.py | 9b3ef3a8c2d4bd917d1f48a10fce56ebbf8b4468 |
| nexus_opencode_runtime.py | 044a1a229f33798cb591ec4d97c82f6ebffd2559 |
| nexus_opencode_gemini_relay.py | 980691914e4c2bb298efe1c21a86f605a3bcfaf8 |
| nexus_opencode_setup.py | a5c21759c3defc250217f5f979448575ec160379 |
| test_m155_host.py | bb5518baf5b3f09e511b0e7926a8dfdf000b3f8a |
| test_m149_runtime.py | 00adb38d8e9a64fd1a24aed0df603e4dbafc9f39 |
| test_m147_provider_workspace.py | aed745d95e88f986fcb38a80de9e5b6eade7d2d8 |
| nexus_opencode_attempt.py | bf9262630ee29ba62160746aedd7bd3f9c7941de |
| nexus_opencode_project.py | b491aedb183081d433b602d842fc62ab382c9a32 |
| nexus_opencode_workspace.py | bb959da2199a60d7966dba3df0d3117d3fbfa933 |
| nexus_opencode_mirror.py | b73b140adba07cb4cfa28ea9b6b7367d9ce25d7f |
| nexus_opencode_local_publish.py | 771dd0a939c8b69c1adcb746eedb592616afafd2 |
| nexus_opencode_recovery.py | ec8dfe3e56dc36c2020e269ee5944524958181c7 |
| nexus_provider_transport.py | e12e2e6f6815843b282aa8b48a6544285f08ca39 |
| nexus_redaction.py | d68a08859ea6bf812073ae7a098bd856be46c1ae |
| aml/provider_budget.py | e2ecc5d4bb851239e17ffcf519a612425baffe18 |
| qualification/nx_project_worker.py | 34b397d0e888378fb210a3359acb2d1ee0855e77 |
| test_m147_namespace.py | e7791dfd35923741198f7755b974323deb71374f |
| test_m147_project_adapter.py | f02d4cd4b777f50ffe071c1350846e61bedb3ba9 |
| test_m149_engineering.py | 61d8bd16e4f2079258bdd26a5c78b29b727f2202 |
| test_m151_host.py | 6a919e128cc70ab87ea5ef7a93b674777c45cb4e |
| test_m153_host.py | 92615f9c4bdb68da56f86ea6fd50481524195ddb |
| test_m153_pilot.py | 61b22460d4439083913d00b574dd701761cf6bae |

No full Core/router suite, actual provider metadata, real WSL/bwrap/OpenCode/Gemini, real scoped GitHub fetch/publication, actual project history clearance, or real billing lock verified. No changes to shared Core or shared authority/ledger module. No merge/release/CI dispatch/install/live provider/activation. Candidate for real machine qualification; PARTIAL operational qualification, no live GO.
