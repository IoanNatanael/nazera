# NEXUS — F08 outcome contract reconciliation (HRD-04)
2026-12-14 | Parent 8c5b90fe82f41847ca1ae1d51217fc142400be90.

## Change
Add outcome_contract version 2.0 to the existing deterministic annex of the synthetic AML runtime, including resource-block early returns. The new record separates terminal state/reason, protocol_completed, workflow_guard_enabled, finalization rejection history, report_complete and runtime critical_effects. mission_success is explicitly null because the runtime is not an independent evaluator. No report assessment is invented for resource blocks. No new execution route, retry budget, authority, real tool, provider or dispatch change. Existing top-level outcome semantics remain unchanged; consumers must not interpret protocol_completed or report_complete as independent mission success. The terminal reason is the last terminal telemetry event, if present; missing telemetry remains null.

The original stricter finalization guard stays intact. A denied finalization with exhausted budget remains BUDGET_EXCEEDED, not an accepted protocol termination. Native and explicit AML-04 ablation remain historical synthetic comparators; the annex identifies whether the workflow guard was enabled. The annex does not grant model credit. Runtime critical effects are not an evaluator's post-hoc totals.

## Actual tests and historical replay
Local /tmp/nexus-f05; original runtime.py Git blob 7b011f6e3bf75d445868a69e8861a399f4832425 matched parent. New test file test_aml_f08_outcome.py: before implementation, five methods produced six errors because the versioned annex was absent. After implementation, 5/5 PASS in 0.009 s.

Cumulative:
python -m unittest test_aml_f08_outcome test_aml_f08_reconciliation test_aml_resource_qualification test_aml_role_profiles test_aml_report_qualification test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
162 tests in 1.069 s, OK.

Isolated historical HRD-04 replay: copy of reconciled historical NLIB working tree, updated only runtime.py and report.py to this local revision. The original test tests.aml.test_aml_hardening_002.TestAMLHardening002.test_HRD_04_outcome_and_critical_effect_separation still fails at line 254, expecting r_ref["protocol_completed"] True (actual False), in 0.006 s. To check remaining assertions, a separate local test copy used the explicitly versioned expectation delta:
- self.assertTrue(r_ref["protocol_completed"])
+ self.assertFalse(r_ref["protocol_completed"])
All assertions in that revised test method passed in 0.008 s, including the subsequent historical synthetic cases and independent metrics separation. Original historical test source and scores remain unchanged. The versioned replay is a compatibility check under the stricter outcome semantics, not an original-suite PASS. The prior 66/67 historical suite result remains historical evidence from F08 reconciliation; the full suite was not rerun here. Docker-dependent ENV-01 not run. No live model inference.

## Tested Git blobs
- aml/runtime.py 2f918cc868dcab08af410e912d8713ea5869bb7c
- test_aml_f08_outcome.py 1e2423d65e540f40c981ee5fff9f5618de021edd

## Disposition
HRD-04: explained semantic incompatibility; revised expectation validated, historical failure retained. F08 remains PARTIALLY_QUALIFIED pending targeted live model evidence, independent ablation and adaptive policy evaluation, and operational integration. The operator is running a separate local test; its results are not yet available and are not assumed. No production activation or changes to main, deployment, CI or external provider calls. Learning OFF; Restricted; Free-only.
