# M149 — Offline execution evidence (PARTIAL)

Production source snapshot: `1ed09c2a2ac53ae6325a14253b59d8f8b8c3c3d5`
Tree: `95726bc34c5cf4a874c29987b7879eac07399c6d`
The final delivery adds only the runtime test and evidence/documentation after that
snapshot. Exact source and test blobs reconstructed and checked using git hash-object
before running. Direct GitHub clone failed with DNS resolution (exit 128). GitHub
connector readback provided sources; this was not a full checkout.

Environment: Linux 6.18.64 x86_64, Python 3.13.5, Git 2.47.3.
bubblewrap and opencode unavailable. No real credentials or inference; temporary
bare Git remotes only. No installation or CI dispatch.

| File relative to nexus | Verified Git blob SHA |
|---|---|
| nexus_opencode_project.py | b491aedb183081d433b602d842fc62ab382c9a32 |
| nexus_opencode_workspace.py | bb959da2199a60d7966dba3df0d3117d3fbfa933 |
| nexus_opencode_attempt.py | 4d5b23ec74f5db4f46706560146a6fb7411a44e6 |
| nexus_opencode_runtime.py | f9b58dcb7d061293132904061f7d67fc6f8e52e2 |
| nexus_opencode_mirror.py | b73b140adba07cb4cfa28ea9b6b7367d9ce25d7f |
| nexus_opencode_local_publish.py | 771dd0a939c8b69c1adcb746eedb592616afafd2 |
| qualification/nx_project_worker.py | 34b397d0e888378fb210a3359acb2d1ee0855e77 |
| nexus_opencode_gemini_relay.py | 1a97073cda8e3d6cff6b4dbeb02b7fe8273a61cf |
| nexus_provider_transport.py | e12e2e6f6815843b282aa8b48a6544285f08ca39 |
| nexus_redaction.py | d68a08859ea6bf812073ae7a098bd856be46c1ae |
| aml/provider_budget.py | e2ecc5d4bb851239e17ffcf519a612425baffe18 |
| test_m149_engineering.py | 61d8bd16e4f2079258bdd26a5c78b29b727f2202 |
| test_m149_runtime.py | 1bdc08c7b502bf79632c56d6d456505f51813bf6 |
| test_m147_project_adapter.py | f02d4cd4b777f50ffe071c1350846e61bedb3ba9 |
| test_m147_provider_workspace.py | e8fe838942848c6d968a1f10db5eb2851e467c31 |
| test_m147_namespace.py | e7791dfd35923741198f7755b974323deb71374f |

## Observed command/output

```text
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

Ran 24 tests in 29.144s
OK (skipped=2)
EXIT:0
```

Output above condensed to omit fully qualified class names and ephemeral memory
addresses. Two ResourceWarning messages for unclosed sqlite3 connections appeared
in the test process (test code uses sqlite3 connection context managers without
explicit close). No failing assertion; follow-up fixture cleanup is appropriate.
9 new PASS + 13 M147 regression PASS + 2 NOT_RUN = 24 tests.

Actual local evidence: cloned distinct main and feature refs; pinned path/blob,
Unicode/dotfile; modified local files, observed baseline failure and final pass,
failure, diagnostic no-change; no LOCAL commit/push; scoped optional bundle
delivery to disposable bare remote; local exact-ref mirror fetch; shared SQLite
quota reservation across two independent jobs with cooldown and subsequent daily
exhaustion; no launch after preflight denial, duplicate or interrupted attempt.
The fake worker substituted namespace launch and model behavior, while actual
host protocol, worker test/diff helpers, runtime, local Git and ledger executed.
This is not actual OpenCode/Gemini qualification.

NOT_RUN: actual namespace/child process isolation, real CLI/Windows-WSL/Gemini,
real GitHub refresh/publish through adapter, server-side scope/lease and
in-flight cancellation, production authority/free-tier/data policy services,
full NAZERA regressions, independent qualification. No merge, installation,
release, live provider call, CI dispatch or activation.

Disposition PARTIAL, integration candidate for review; do not activate.
