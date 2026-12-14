# NEXUS — F09.6: combined diagnostics and qualification disposition
2026-12-14 | Parent 2b2ba54d01665018af05ac34c84fe639a5484871.

## Implementation
Combine existing read-only status and resource observations into one versioned JSON result. Gemma CPU observation is opt-in. Preserve individual results, start/end UTC timestamps, and distinguish PRIMARY_OBSERVATIONS_OK, LIMIT_OR_NOT_READY_OBSERVED, and UNKNOWN. Candidate success does not replace an unavailable Ornith primary. Candidate failure does not alter a positive primary observation. No-argument usage prints help. No inference, dispatch, retry, fallback, model lifecycle management, or production setting change.

Commands (from nexus directory):
python nexus_f09_diagnostics.py --check
python nexus_f09_diagnostics.py --check --include-gemma

Exit 0 means positive primary observations only; not overall qualification or candidate acceptance. Sampling is sequential, not atomic. No slot reservation, hardware admission or production readiness is inferred.

## Executed tests
Local /tmp/nexus-f05. Verified existing nexus_ornith_status.py and nexus_ornith_resources.py Git hashes against the parent. Eight new deterministic tests use mocked resource and endpoint readings. Executed:
python -m unittest test_f09_diagnostics test_gemma_cpu_status test_ornith_status test_ornith_resource_window test_ornith_contention test_ornith_resources test_aml_f08_outcome test_aml_f08_reconciliation test_aml_resource_qualification test_aml_role_profiles test_aml_report_qualification test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
203 tests in 1.304 s, OK. No real inference, physical resource sampling or external provider calls during these tests.
Tested new Git blobs:
- nexus_f09_diagnostics.py d389df0f2f15f781c939fae9dbf88ecd101509d0
- test_f09_diagnostics.py 3a5e58440c093eb0beeee4b7f67f2c63b8ddcf42

## F09 disposition: PARTIALLY_QUALIFIED
F09.1/2 read-only individual diagnostics implemented. F09.3 cooperating same-process threads qualified with simulated inference. F09.4 finite resource window implemented, hardware workload overlap not verified. F09.5 Gemma CPU diagnostic prepared, no operational fallback integration. F09.6 combined diagnostic implemented and tested offline.
Remaining acceptance evidence: actual Windows status and resource readings, model identity and physical placement, realistic workload including NEXUS/browser, real single-slot contention and timeout recovery, model quality and independent security review. No automatic alternate routing or production Agent acceptance. Historical NX-HW-005 feasibility is not full-runtime validation. F08 live model evidence remains pending. Operator's ongoing tests have not been accessed.
F10 preparation may proceed independently as read-only inventory and qualification of existing executor contracts, without activating new providers or relaxing approval boundaries. Preserve F12 as the final release qualification gate. No main merge, CI or deployment. Learning OFF; Restricted; Free-only.
