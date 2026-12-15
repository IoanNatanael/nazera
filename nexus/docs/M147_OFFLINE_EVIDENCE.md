# M147 — Offline execution evidence (PARTIAL)

Source under test: `538ac25e66e6054c185b0c44dc9d78c962ba1c6d`
Tree: `d1f2c7957637aaaa113193319b63a2c5a0f8f03c`
Base: `8b1a6218f896ed98c056119c1359025b67c14a90`

Environment: Linux 6.18.64 x86_64; Python 3.13.5; Git 2.47.3.
No bwrap or opencode installed. GitHub direct clone in this execution
environment failed DNS resolution; source was read through the authorized
GitHub connector, reconstructed in an isolated temporary directory, and
verified against the Git blob hashes below before running the focused suite.
This was not a full repository checkout or full regression suite.

## Exact tested source blobs

| Path (relative to nexus) | Git blob SHA |
|---|---|
| nexus_opencode_project.py | 32be804c44a1f4689e5ef5443246b99a321e7376 |
| nexus_opencode_gemini_relay.py | 1a97073cda8e3d6cff6b4dbeb02b7fe8273a61cf |
| nexus_opencode_local_publish.py | 484ed5ee5647d253f89471d516002f99d0a66ba0 |
| nexus_opencode_workspace.py | c15306b4dc2faafc87d6540a715b04d6f37c818b |
| nexus_provider_transport.py | e12e2e6f6815843b282aa8b48a6544285f08ca39 |
| nexus_redaction.py (unchanged dependency) | d68a08859ea6bf812073ae7a098bd856be46c1ae |
| aml/provider_budget.py | e2ecc5d4bb851239e17ffcf519a612425baffe18 |
| test_m147_project_adapter.py | f02d4cd4b777f50ffe071c1350846e61bedb3ba9 |
| test_m147_provider_workspace.py | e8fe838942848c6d968a1f10db5eb2851e467c31 |
| test_m147_namespace.py | e7791dfd35923741198f7755b974323deb71374f |
| qualification/nx_project_worker.py (syntax only) | 516251739cef2f043dc341b881d6fb713e931659 |

## Command and observed output

```text
python -m unittest -v test_m147_project_adapter test_m147_provider_workspace test_m147_namespace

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

Ran 15 tests in 4.814s
OK (skipped=2)
EXIT:0

python -m py_compile qualification/nx_project_worker.py
EXIT:0
```

13 PASS; 2 NOT_RUN. The fake subprocess test used a real local Git
commit, bundle, push and readback against a disposable bare remote;
it did NOT run an actual namespace or OpenCode. Provider tests exercised
real local SQLite transactions with mocked HTTP responses, no network.
No provider credentials or real requests used.

## Unresolved gates

- Actual bubblewrap isolation, outside-path and environment exclusion, and
  namespace child-process termination: tests authored but NOT_RUN.
- Actual OpenCode CLI/model compatibility and Windows/WSL pilot: NOT_RUN.
- Trusted runtime wiring for standing authorization, independent free-only
  proof, actual model/quota readiness, data/history clearance, external
  STOP/PAUSE and server-side branch-scoped credentials/lease: required.
- Host Git operation cancellation during an already-running push/helper,
  provider token/model-response usage and remote quota evidence, independent
  test evidence and durable attempt dedup: not qualified.
- Existing legacy route and full project regressions: NOT_RUN. Active route
  replacement and shared orchestrator wiring intentionally deferred.
- No main merge, release, CI dispatch, installation, live provider call,
  real operational remote push or NAZERA activation.

Disposition: PARTIAL; eligible for Project Control review only, not a
release or live execution acceptance.
