# NEXUS — ORNITH-06.8 / F08: AML-09 frozen role profiles
2026-12-14 | Parent bb94f9bb438c55ac0dedd2f8eef0993ff18d9960.

## Implementation
Centralize the already qualified provisional transport limits in the existing AML profile module. Two frozen, versioned role profiles share ornith:9b: brain (768 output tokens, 120 s HTTP timeout, 8000 output chars) and agent_fixture (2048 output tokens, 180 s HTTP timeout, 16000 output chars). Both retain the 40000-byte input guard. The internal llama.cpp transport now selects a fixed role rather than accepting caller-supplied arbitrary limits. Unknown roles fail before transport. Qualification receipts include the selected role, version and canonical SHA-256 profile hash. Existing exported limit constants remain aliases to the frozen profiles.

No increase in budgets, permission changes, inference retry, provider fallback, new engine, actual agent execution, or hardware-profile changes. The static synthetic fixture remains inert. Profile identity covers these transport limits, not the physical server or model binary. The existing generic AML profile resolver and historical configs are unchanged. Cognitive prompt strategies, adaptive budgets and regeneration policies have not been independently qualified or changed; no claim of improved model reasoning.

## Tests executed
Local snapshot /tmp/nexus-f05, Python 3.13.5 Linux. Verified four original modified source blobs against the GitHub parent. Before changes the selected cumulative suite ran 138/138 methods PASS in 1.136 s.
After changes:
python -m unittest test_aml_role_profiles test_aml_report_qualification test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
144/144 methods PASS in 1.201 s. Six new tests. Mocked inference and simulated local HTTP fixtures only. No live model or external provider calls.

Tested Git blobs:
- aml/models/profiles.py c46c49dc8d025b46374f110d7398ea41f3083d56
- nexus_llama.py 6260dbce82f64401c25570da83ce15b4c352a70c
- nexus_ornith_fixture.py 3569eb79cf6897f222777813828fb745cab875b9
- nexus_ornith_qualification.py 41a60a6f85a64f45310633fe3335c103b8d9d12b
- test_aml_role_profiles.py 1b94bdac1c7bdf68eb3ec08d2da8cbad18c49430

## Remaining gates
AML-10 resource handling and actual single-slot server qualification; live Windows compatibility; operational Agent integration, full historical regression and independent security review. No production activation, main merge, deployment or CI initiated. Learning OFF; Restricted; Free-only.
