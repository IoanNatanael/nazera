# NEXUS — F09.3: local contention qualification
2026-12-14 | Parent 5ea1631f80dae8bece2dcbba01ae2b1264ee6957.

## Change
Reuse existing shared process-local reentrant lock. Distinguish a refused busy request through LocalInferenceBusy, a RuntimeError subclass; preserve existing Romanian diagnostic and caller compatibility. The existing qualification receipt records the distinct exception type. No lock algorithm, inference budget, automatic queue, retry, fallback, task dispatch, authority, role prompt, provider, or production default changed. Existing pair status remains ERROR, and the second fixture is not attempted when the first is busy.

## Executed tests
Local /tmp/nexus-f05, Python 3.13.5 Linux. Before editing, nexus_llama.py and nexus_ollama.py Git blobs matched the published prior versions. Four new concurrent tests use separate real Python threads and a mocked transport with explicit barriers; no live inference, external requests or candidate execution. Tested both directions of contention, lock release after failure and distinct busy receipt.
python -m unittest test_ornith_contention test_ornith_status test_ornith_resources test_aml_f08_outcome test_aml_f08_reconciliation test_aml_resource_qualification test_aml_role_profiles test_aml_report_qualification test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
183 tests in 1.443 s, OK.
Tested new Git blobs:
- nexus_llama.py 8bd6b780c95121de599478d8284a9f9bd9f98285
- test_ornith_contention.py 11c3fe3b0fa15eb7a18ce0ea3776c0a3c5b13f00

## Limits
Only the current process's cooperating threads are covered. A reentrant lock permits nesting by its owner; no claim of cross-process exclusion, physical server slot reservation, remote cancellation, or actual server completion after a client timeout. The deterministic monitoring loop itself was not tested for liveness under inference. Full Agent integration, CPU/GPU live qualification, independent security review and F08 model-level evidence remain open. No new operational execution or permissions. Learning OFF; Restricted; Free-only. Main untouched. No merge, CI or deployment initiated.
