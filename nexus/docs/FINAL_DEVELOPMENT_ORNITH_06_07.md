# NEXUS — ORNITH-06.7 / F08: AML-08 report integrity qualification
2026-12-14 | Parent 5bb08fb9fd9e49226aa44a678bbcba704d5f0531.

## Findings and correction
The existing ReportAssessment.complete could remain true with unsupported claims. Malformed structured claims were ignored or caused exceptions, and some unverified evidence could enter confirmed_evidence or ground hashes in narrative reports. Reuse the current assessor, deterministic annex and provenance contract rather than add another evaluator.

The patch rejects malformed claim collections, entries and reference lists without treating them as successful claims; counts unsupported claims against report completeness; permits claim grounding and confirmed annex entries only from eligible provenance and OBSERVED/DERIVED status; and excludes unverified hashes from narrative grounding when tool observations exist. Raw model output, missing subjects, contradictions, non-reporting completeness_ratio=None, and separation of the annex from model credit are retained. The final status of a report is not equivalent to completion of a protocol.

## Actual tests
Local snapshot /tmp/nexus-f05; original report.py blob 14e58de198e3eee6f0c18c1c5aae30eeb5ef3c03 matched the parent. Authority, evidence registry, runtime and authority-test hashes also checked.
Before patch: 9 new methods, 12 failed assertions and 3 errors (including subtests).
After patch: 9 new methods pass.
Cumulative command:
python -m unittest test_aml_report_qualification test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
138 tests in 1.104 s, OK.
Separate compatibility check using the preserved NLIB tests from /tmp/nexus_f04_nlib against the current local report module: REP-01, REP-02, REP-03 and HRD-02, 4/4 PASS (0.004 s).
No real model inference or external API calls in these checks.

Tested Git blobs:
- aml/validation/report.py 15273734eb62b22f8c61761dba40b4597ef89a84
- test_aml_report_qualification.py e5dbe614fd7a60aa5f8893d8195b16d527ba07e1

## Limits
Report validation remains deterministic and heuristic, not general proof of semantic correctness. The reference assessor still relies on run-scoped registry identities and does not independently authenticate evidence or resolve all conflicting observations. The runtime can separately mark protocol completion even if report regeneration is exhausted; this increment changes assessment only, not terminal-state semantics or dispatch. Consumers must distinguish protocol completion from report completeness. No historical rescore, full historical regression, live Windows qualification or operational Agent integration. Main untouched. No merge, CI or deployment. Learning OFF; Restricted; Free-only.
Next: reconcile AML-09 profiles and AML-10 resource constraints with the single-slot Ornith reference profile, preserving current authorization and defaults.
