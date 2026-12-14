# NEXUS — F10.2: distinguish local presence from executor availability
2026-12-14 | Parent b07b04a799983ee982870dc7af4bca297bd09f6d.

## Scope
Reuse the existing offline provider inventory and readiness report. No real provider requests, executor invocation, routing changes, automatic selection, or permission expansion. A missing/malformed inventory observation is UNKNOWN, not a verified absence. A failed OpenCode executable lookup (OSError) retains unknown state. A malformed injected Gemini key value is not converted into a positive presence result. Explicit false retains the previous not-detected classification. Unchecked providers retain NOT_CHECKED. All runtime availability fields remain UNKNOWN because this review is offline, and operational_qualified remains false. No additional key access or disclosure; no executable launches.

The readiness schema advances from 1.1 to 1.2; the prior F10.1 version assertion was updated solely for the version increment. Existing static grading, fingerprints, budget estimates, approval controls and no-selection semantics remain unchanged. Actual Codex desktop availability, live provider quota, executor runtime health and permission status remain unverified.

## Executed tests
Local /tmp/nexus-f05; original qualification and readiness hashes verified against remote. Before changes six new methods produced nine failed assertions and four errors including subtests. After changes:
python -m unittest test_f10_executor_status test_f10_readiness_evidence test_provider_readiness test_provider_comparison test_provider_qualification test_provider_budget -q
58 tests in 0.122 s, OK.
Selected cumulative suite (previous 255 methods plus six new methods): 261 tests in 1.404 s, OK. Provider transport tests use mocks. No physical Windows runtime testing or external provider calls.
Tested Git blobs:
- aml/provider_qualification.py 32baf93b5668804b16e482d2a9ccc556ab72818f
- aml/provider_readiness.py 9874be73f3d149efaac9cf8f5f14a10f694d547e
- test_f10_readiness_evidence.py b033ef6a635d4ec6f8438e44fb118d9b5850ea21
- test_f10_executor_status.py 7157a8ce3a02a07924655ae568ed5725c942e5fa

## Disposition
F10.2 offline status semantics implemented. This is not a live availability monitor. F10.3: review existing approval boundaries and human-visible alternative status; preserve explicit authorization and do not introduce automated fallback. F08/F09 real qualification gates remain open. No merge, CI or deployment. Learning OFF; Restricted; Free-only.
