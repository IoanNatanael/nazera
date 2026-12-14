# NEXUS — F09.5: Gemma CPU candidate diagnostic preparation
2026-12-14 | Parent 938d39410bd5fe7deb67a5b5d067a5c67bde4fcf.

## Scope and evidence
Reuse the F09.2 read-only status contract for the manually configured Gemma CPU candidate, retaining the existing Ornith endpoint and primary role. The historical NX-HW-005 report (see F09.4) supports feasibility on port 8081 with alias gemma4:e4b, not operational qualification. No provider, executor, dispatch, automatic fallback, or model start/stop added.

Explicit command: python nexus_ornith_status.py --check-gemma

The command queries only the fixed loopback candidate endpoint, with at most two GETs, the existing timeout and response size limit, and the same strict alias and status checks. HTTP transport exceptions such as incomplete reads now yield UNKNOWN for either diagnostic. No-argument behavior remains help only. The existing --check Ornith command and result shape remain compatible. A positive Gemma status means the endpoint reports a healthy service and lists the expected alias, not that the physical model is verified, CPU placement is verified, its slot is free, or it is qualified for production. The result explicitly identifies the candidate-only status and false fallback_activated, cpu_placement_verified, production_ready, model_identity_verified and inference_performed fields. No live server contact or physical GPU/CPU sampling performed here.

## Executed tests
Local /tmp/nexus-f05; original status, resources and llama transport hashes checked against the prior published tree. Six new tests with mocked status responses and CLI checks. Ran selected cumulative suite:
python -m unittest test_gemma_cpu_status test_ornith_status test_ornith_resource_window test_ornith_contention test_ornith_resources test_aml_f08_outcome test_aml_f08_reconciliation test_aml_resource_qualification test_aml_role_profiles test_aml_report_qualification test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
195 tests in 1.367 s, OK. No real inference, external provider calls, CI or production activation.

Tested Git blobs:
- nexus_ornith_status.py bcb9115c1b2fad0bb7de6206d96ec223949ae3f3
- test_gemma_cpu_status.py 89ac910a01f7aca7b740c591aa15668f45bdf072

## Disposition
F09.5 candidate diagnostic preparation only, not operational fallback integration. Actual CPU placement, concurrent workload headroom, model quality, and operator-authorized routing remain unqualified. F09.6 should consolidate existing diagnostics and define acceptance evidence; prior F08 and continuity gates remain open. No claims of completed operational qualification. Learning OFF; Restricted; Free-only. Main untouched. No merge or deployment.
