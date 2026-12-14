# NEXUS — ORNITH-03.1: bounded Agent fixture integration
2026-12-14 | Parent b5a72f671ccee753d78210bc190145f05ba3ae05.

## Scope
Reuse the existing NX-E2 synthetic arithmetic fixture and static evaluator (aml/executor_fixture.py blob 45ca8798acd981c599a1f89c4caf4c58f24f8da0). No new evaluator or change of historic scores. The new explicit qualification entry point requests one local llama.cpp completion on this fixed fixture. Candidate source is data only; never executed, applied or written. No arbitrary prompts, tools, real workspace, dispatch, retry, fallback or autonomous execution.

The Brain adapter retains its existing 768-token output cap and 120-second HTTP timeout. Both paths reuse the same internal transport, model alias and process-local inference lock. The fixed Agent fixture uses a 2,048-token cap and 180-second HTTP timeout; these are provisional limits, not a measured wall-clock budget. Contexts are constructed separately and cache_prompt remains false. No change to server launch flags or production settings. This does not establish server-wide scheduling or physical cache isolation.

## Actual offline tests
Local snapshot /tmp/nexus-f05: baseline hashes checked against the remote parent for the adapter, static evaluator and existing fixture tests. Ran:
python -m unittest test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
78/78 methods PASS in 1.108 s. Seven new tests cover separate request budgets and context, shared-lock contention, no retry after failure, incorrect and extra-code candidate rejection, no default inference, and fresh messages. Transport mocked; no actual llama.cpp inference. Existing static evaluator tests also verify candidate code is never executed.

Tested Git blobs:
- nexus_llama.py: 38715d37b414454149bfa0f34b4f5c9a953d97be
- nexus_ornith_fixture.py: 6c43fe7e96aa8122ff3718e66718328870d8db85
- test_ornith_fixture.py: 9ae354d001298c94811ddf588ceb456353464536

## Remaining gates
ORNITH-03 is partial: fixed-fixture integration only, not the existing operational Agent integration. Verify one explicit synthetic run on Windows with the reference llama.cpp server before accepting the fixture path. Actual model quality, server compatibility, cancellation, full role-session separation, resource scheduling and operational Agent qualification remain open. No UI change, production settings change, merge, or deployment. Learning OFF; Restricted; Free-only.
