# M151 — Execution evidence and unresolved gates (PARTIAL)

Source snapshot: `76b329ccb98d56aa014b15c4c563b1cfa1b6e0ce`
Tree: `6bb296b3588dfcce512d72efab496f73159a2fe9`
Base: `508b4264ccccd4651aa62960d90162bfc17e737d`

Environment: Linux 6.18.64 x86_64, Python 3.13.5, Git 2.47.3.
Reused the locally reconstructed M147/M149 files and verified their Git
blob hashes against the candidate tree; reconstructed the new host and host
test from the GitHub connector, verified exact Git blob hashes. No DNS retry,
no full checkout, no real provider or installation. This is not a full
orchestrator regression run.

| Exact exercised file relative to nexus | Git blob SHA |
|---|---|
| nexus_opencode_host.py | 1c9981f019ba13c1af1cba3d966e5e1e352cdf9b |
| test_m151_host.py | 6a919e128cc70ab87ea5ef7a93b674777c45cb4e |
| nexus_opencode_project.py | b491aedb183081d433b602d842fc62ab382c9a32 |
| nexus_opencode_runtime.py | f9b58dcb7d061293132904061f7d67fc6f8e52e2 |
| nexus_opencode_workspace.py | bb959da2199a60d7966dba3df0d3117d3fbfa933 |
| nexus_opencode_attempt.py | 4d5b23ec74f5db4f46706560146a6fb7411a44e6 |
| nexus_opencode_gemini_relay.py | 1a97073cda8e3d6cff6b4dbeb02b7fe8273a61cf |
| nexus_opencode_local_publish.py | 771dd0a939c8b69c1adcb746eedb592616afafd2 |
| nexus_opencode_mirror.py | b73b140adba07cb4cfa28ea9b6b7367d9ce25d7f |
| nexus_provider_transport.py | e12e2e6f6815843b282aa8b48a6544285f08ca39 |
| nexus_redaction.py | d68a08859ea6bf812073ae7a098bd856be46c1ae |
| aml/provider_budget.py | e2ecc5d4bb851239e17ffcf519a612425baffe18 |
| qualification/nx_project_worker.py | 34b397d0e888378fb210a3359acb2d1ee0855e77 |
| test_m147_namespace.py | e7791dfd35923741198f7755b974323deb71374f |
| test_m147_project_adapter.py | f02d4cd4b777f50ffe071c1350846e61bedb3ba9 |
| test_m147_provider_workspace.py | e8fe838942848c6d968a1f10db5eb2851e467c31 |
| test_m149_engineering.py | 61d8bd16e4f2079258bdd26a5c78b29b727f2202 |
| test_m149_runtime.py | 1bdc08c7b502bf79632c56d6d456505f51813bf6 |

Observed:
```text
python -m py_compile nexus_opencode_host.py
EXIT:0

python -m unittest -v test_m151_host
test_free_only_cooldown_stop_and_protected_delivery ... ok
test_native_host_local_and_saved_attempt ... ok
test_text_without_tools_and_shared_quota ... ok
test_label_and_json_contract ... ok
Ran 4 tests in 3.889s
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
Ran 24 tests in 29.078s
OK (skipped=2)
EXIT:0
```

Output condensed to omit fully qualified class names and ephemeral memory
addresses. Two pre-existing sqlite3 ResourceWarnings in M149/M147 fixtures.
Totals: 4 new host PASS, 22 adapter regression PASS, 2 namespace NOT_RUN.
Eight additional actual-store/router tests in test_m151_executor_integration.py
are authored but NOT_RUN; the full orchestrator dependency graph was not
reconstructed in the local test environment. Legacy fallback/snapshot,
directive, reporting, full-project suites also NOT_RUN. The new route changes
historical snapshot approval and text transport expectations; old tests must be
reviewed for intentional contract changes, not weakened to make them pass.

Actual host fixture: native host config/CLI version/policy fixture, existing
M149 run_task, real local Git source and exact file retrieval, actual baseline
failure/final pass test processes, local no commit/push, evidence/hash readback,
same attempt saved result and conflicting identity rejection, quota cooldown,
Free-only denial, protected/unauthorized GIT denial, PAUSE and text-only shared
quota. HTTP and namespace/CLI model behavior substituted. No production trust
or real Gemini claim.

## Exact unexecuted integration blobs
- nexus_orchestrator.py: 5fe9d476ed860e909c7d73781b31806948d4191b
- nexus_engineering.py: d10b23fc0fecaf15fb0e4ab7e72de0a41569dd6a
- test_m151_executor_integration.py: f8a2e092cb4a57bb91093dd3d8df825cd858c747

## Overlap and remaining gates

Orchestrator edits limited to admission (add_missions OPENCODE auto_approve
clause, approve/approve_all), local control (_active_local_control,
pause_local_mission, continue_local_mission), quota polling (_refresh_limits),
and local execution (_run_step, nested _try_codex_fallback).
No edits to recover_after_restart, _recover_interrupted_step, recovery
supervisor, outbox, parser, backend or route UI. The admission hunk requires
Project Control reconciliation with M150 if it also changed admission.
nexus_engineering.dispatch uses the existing store and exact attempt fence;
the old approval/replay CLI is retired, historical helpers remain.
M150 recovery hook is read-only for saved store results; automatic recovery
from a host journal where store persistence was interrupted still requires
M150 integration. No replay. WSL actual transport and descendant termination,
actual OpenCode/Gemini provider/free-tier observations, production standing
policy program and credentials, GitHub refresh/publication scope and lease,
full router/directive/legacy regression and independent review remain gates.

No main merge, release, install, live provider, CI dispatch, real operational
adapter push or NAZERA activation. PARTIAL integration candidate, not GO for
live use.
