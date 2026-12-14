# NEXUS — F10.4: integrity of preserved report evidence
2026-12-14 | Parent 47268e5eea033b3e5b5d6956db01a0131bbdcd44.

## Finding and change
Reviewed existing read-only continuity and report inventory together with F05.2 checkpoint evidence and F10.3 approval boundary. report_index previously accepted duplicate JSON keys, duplicate mission IDs, and NaN metadata; a missing mission list could disappear from the diagnostic, and a malformed storage key could interrupt inventory of subsequent valid reports. Reproduced on inert fixtures. Reuse AML strict JSON parsing; require an explicit mission_ids list with unique string members; validate existing deferred_report/confirmed_report key prefixes and nonempty IDs; surface invalid records instead of associating them with a mission. Preserve deduplication of valid report IDs across pending and stored records. No original record is rewritten, deleted or acknowledged. No new resume path, dispatch, retry, fallback, permission or execution behavior. This is diagnostic candidate discovery, not validation of the full persisted report or proof of its receipt. A valid separate record with the same ID may still be inspected alongside an invalid-record warning; existing downstream checks remain necessary.

## Actual local tests
Local /tmp/nexus-f05. Baseline report_diagnostic.py, continuity_status.py, nexus_recovery.py, test_cco_evidence.py and test_f05_checkpoint_evidence.py Git hashes checked against the previously retrieved remote versions.
Before change: python -m unittest test_f10_progress_evidence -q: 5 tests, 3 failures and 1 error, 0.002 s.
After change: python -m unittest test_f10_progress_evidence test_f05_checkpoint_evidence test_cco_evidence test_cco_continuity test_recovery_0911 test_cco_local_recovery -q: 50/50 PASS in 4.778 s.
Selected cumulative command:
python -m unittest test_f10_progress_evidence test_f10_approval_boundary test_f10_executor_status test_f10_readiness_evidence test_provider_readiness test_provider_comparison test_provider_qualification test_provider_budget test_f09_diagnostics test_gemma_cpu_status test_ornith_status test_ornith_resource_window test_ornith_contention test_ornith_resources test_aml_f08_outcome test_aml_f08_reconciliation test_aml_resource_qualification test_aml_role_profiles test_aml_report_qualification test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
271/271 PASS in 1.491 s. These suites overlap; do not sum their counts. Synthetic fixtures, temporary stores, mocks and loopback tests. No real model calls or production registry changes.

Tested Git blobs:
- nexus_ui/report_diagnostic.py d1d6e17a74d046de278e291a25db0e7d9df4c096
- test_f10_progress_evidence.py e912da92c6748cab92e32e99a8d7b685ea4f0e97

## Disposition
F10.4 diagnostic preservation and selected existing recovery regressions verified offline. No actual cross-executor migration, real interruption/resume, Windows engineering replay or real coordinator receipt qualified. F10.5 next: integrated reconciliation of existing evidence and open acceptance gates. Preserve F12 as final release gate. Main untouched. No CI, merge or deployment. Learning OFF; Restricted; Free-only.
