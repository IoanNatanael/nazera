# M153 — Observed offline evidence (PARTIAL)

Environment: Linux 6.18.64 x86_64, Python 3.13.5, Git 2.47.3. No bwrap or opencode detected. Reused reconstructed M151/M149/M147 local sources; no clone retry. Verified exact source blob hashes from connector; all changed code blobs below equal locally tested bytes. No live calls, credentials, actual checkout writes or installation.

## Commands and outcomes

```text
python -m unittest -v test_m153_host test_m151_host
test_corrupted_or_incomplete_journal_never_replayed ... ok
test_setup_check_without_network_or_write_credentials ... ok
test_two_independent_jobs_and_restart_with_expired_provider ... ok
test_free_only_cooldown_stop_and_protected_delivery ... ok
test_native_host_local_and_saved_attempt ... ok
test_text_without_tools_and_shared_quota ... ok
test_label_and_json_contract ... ok
Ran 7 tests in 14.343s
OK
EXIT:0

python -m unittest -v test_m153_pilot
test_exact_na_zera_sample_and_local_test ... ok
Ran 1 test in 4.316s
OK
EXIT:0

python -m unittest -v test_m149_engineering test_m149_runtime test_m147_project_adapter test_m147_provider_workspace test_m147_namespace
test_bad_ref_path_blob_and_protected_destination ... ok
test_durable_duplicate_and_redacted_evidence ... ok
test_local_success_failure_and_no_change ... ok
test_optional_new_branch_delivery ... ok
test_preflight_cooldown_does_not_launch ... ok
test_two_source_refs_and_exact_file ... ok
test_incomplete_attempt_and_free_only ... ok
test_independent_jobs_quota_and_restart ... ok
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
Ran 24 tests in 28.822s
OK (skipped=2)
EXIT:0

python -m py_compile nexus_opencode_host.py nexus_opencode_attempt.py nexus_opencode_recovery.py nexus_opencode_setup.py test_m153_host.py test_m153_pilot.py
EXIT:0
```

Output condensed to omit qualified test names and ephemeral memory addresses. Two pre-existing sqlite3 ResourceWarnings (unclosed fixture connections) in adapter regression. Regression above ran after first M153 commit; all modules imported by those five regression suites, including updated Attempt, are byte-identical in the final candidate. Subsequent host and pilot tests ran against final host/recovery/setup code. Total distinct executed suites: 30 PASS (4 new + 4 M151 + 22 M149/M147), 2 namespace NOT_RUN, 0 observed assertion failures.

**Important combined-process limitation:** attempted the combined single Python unittest invocation twice (60s and 120s execution tool timeout). Latest invocation reported 15 tests ok, then stopped at test_independent_jobs_quota_and_restart before a final result/exit; first invocation stopped at the same test. No traceback establishing cause. Do not characterize combined suite as PASS. The separate-process command in the operational doc avoids this observed combined-process behavior; the separate suites above completed independently. Full router, browser, Core, Windows/WSL, real namespace/Gemini and production policy/credential/publish qualification remain NOT_RUN here.

Observed pilot: exact NAZERA synthetic sample bytes verified as Git blob 1ad07a75bbabad4c9ce8e4cdb143180541ea3cd2 in temporary bare repo; simulated model edit, actual Python test baseline=1/final=0; actual Git HEAD unchanged, original source unchanged and no remote candidate ref. Host sequential fixture ran two independent jobs with distinct pinned source refs, actual local tests and shared quota, verified saved attempt after authority/provider expiry and external STOP, native subprocess --recover protocol, duplicate no relaunch, identity conflict, missing seal, corrupt final/deleted event log, missing final, missing config, denied refresh and no write credentials. Not actual Codex cooldown router execution: M152 responsibility.

## Exact local Git blob hashes

| File relative to nexus | SHA |
|---|---|
| nexus_opencode_host.py | 0765717ca1cf3f9896551fb6626eda88d5bfa024 |
| nexus_opencode_attempt.py | bf9262630ee29ba62160746aedd7bd3f9c7941de |
| nexus_opencode_recovery.py | ec8dfe3e56dc36c2020e269ee5944524958181c7 |
| nexus_opencode_setup.py | 7483fce9f03e77f2b6841b5196daef026d0b64bc |
| test_m153_host.py | 92615f9c4bdb68da56f86ea6fd50481524195ddb |
| test_m153_pilot.py | 61b22460d4439083913d00b574dd701761cf6bae |
| nexus_opencode_project.py | b491aedb183081d433b602d842fc62ab382c9a32 |
| nexus_opencode_runtime.py | f9b58dcb7d061293132904061f7d67fc6f8e52e2 |
| nexus_opencode_workspace.py | bb959da2199a60d7966dba3df0d3117d3fbfa933 |
| nexus_opencode_mirror.py | b73b140adba07cb4cfa28ea9b6b7367d9ce25d7f |
| nexus_opencode_gemini_relay.py | 1a97073cda8e3d6cff6b4dbeb02b7fe8273a61cf |
| nexus_opencode_local_publish.py | 771dd0a939c8b69c1adcb746eedb592616afafd2 |
| nexus_provider_transport.py | e12e2e6f6815843b282aa8b48a6544285f08ca39 |
| nexus_redaction.py | d68a08859ea6bf812073ae7a098bd856be46c1ae |
| aml/provider_budget.py | e2ecc5d4bb851239e17ffcf519a612425baffe18 |
| qualification/nx_project_worker.py | 34b397d0e888378fb210a3359acb2d1ee0855e77 |
| test_m147_namespace.py | e7791dfd35923741198f7755b974323deb71374f |
| test_m147_project_adapter.py | f02d4cd4b777f50ffe071c1350846e61bedb3ba9 |
| test_m147_provider_workspace.py | e8fe838942848c6d968a1f10db5eb2851e467c31 |
| test_m149_engineering.py | 61d8bd16e4f2079258bdd26a5c78b29b727f2202 |
| test_m149_runtime.py | 1bdc08c7b502bf79632c56d6d456505f51813bf6 |
| test_m151_host.py | 6a919e128cc70ab87ea5ef7a93b674777c45cb4e |

Disposition PARTIAL, no production GO. No shared Core edits; handoff recovery API to M152.
