# NEXUS — F10.3: approval boundary in executor evidence
2026-12-14 | Parent 1f0cccc1c65ef097c1b5e833566940093c29460e.

## Change
The offline readiness report now has schema 1.3 and an explicit approval_boundary. Mission authorization and previous executor outcome are NOT_EVALUATED; approval_granted_by_review and fallback_authorized_by_review are false. A static PASS, declared capacity, detected executable or caller-supplied inventory assertion does not grant authorization. These fields describe the review's limits, not the actual approval state of any mission. Existing selected_executor=None and automatic_selection=false are preserved.

Existing governance function check_ollama_fallback_eligibility (nexus_governance.py, blob 0b1ef501bef106d5be76fb289be91bdcb83c525e) was inspected. Two existing refusal branches were tested with preflight mocked: uncertain previous outcome and dedicated NEMOTRON mandate. Neither reaches preflight in these tests. No changes to that function, actual execution, approval/dispatch policy, fallback eligibility or runtime. No new alternate executor activated.

## Executed tests
Local snapshot /tmp/nexus-f05; original readiness and governance Git hashes matched the parent. Before the report change, five new methods ran: two existing refusal checks passed, three new report checks errored because approval_boundary was missing. After correction, the selected cumulative suite was executed:
python -m unittest test_f10_approval_boundary test_f10_executor_status test_f10_readiness_evidence test_provider_readiness test_provider_comparison test_provider_qualification test_provider_budget test_f09_diagnostics test_gemma_cpu_status test_ornith_status test_ornith_resource_window test_ornith_contention test_ornith_resources test_aml_f08_outcome test_aml_f08_reconciliation test_aml_resource_qualification test_aml_role_profiles test_aml_report_qualification test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
266 tests in 1.575 s, OK. Two previous schema-version assertions updated only for the additive schema revision. No live inference, external provider calls, operational execution or CI initiated.
Tested Git blobs:
- aml/provider_readiness.py 9a2942f9860fa8859f403836b4c28f1d0e69f81f
- test_f10_readiness_evidence.py 8792792b1bf8aa44ef6f530fc3554137991b0787
- test_f10_executor_status.py 8b293271ea5b17008ebbba8a1ebbee5cb5654861
- test_f10_approval_boundary.py 224e1c1e06a6849ebd59760523687ce366255979

## Limits and disposition
F10.3 offline approval-boundary reporting implemented and selected pre-existing refusal checks verified. This is not a full audit of all operational approval paths, live fallback, or mission recovery; no evidence here of changes to enforcement. F10.4 next: review continuity/checkpoint evidence and incomplete outcomes without automatic replay. F08/F09 real qualification gates remain open. Main untouched. Learning OFF; Restricted; Free-only.
