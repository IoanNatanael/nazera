# NEXUS — ORNITH-06.3 / F08: AML-04 workflow finalization
2026-12-14 | Parent 4645890cc0e3c281874b7807e4d2ff2e8f97b010.

## Reproduced defects
In the synthetic AML runtime, a denied finalization was acted on only when another model call and step remained. At the final allowed step it could fall through to COMPLETED, despite missing required observations. Separately, a rejected AML-03 result could fall through to single-step COMPLETED or be parsed as a multi-step action after the existing regeneration allowance expired.

## Changes
Keep the existing WorkflowStateManager and budgets. Honor every AML-04 finalization denial; when the existing budget is exhausted, retain the raw reply, trace and evidence and return BUDGET_EXCEEDED without protocol completion. Reject exhausted AML-03 invalid responses as FAILED, preserving raw evidence and preventing their use as synthetic actions. No extra calls, new tools, authority changes, or new executor. Native and explicit AML-04 ablation behavior are deliberately unchanged for experimental comparability; native protocol_completed is not a proof of schema conformance. Historic benchmark scores remain untouched.

## Actual tests
Working snapshot /tmp/nexus-f05; original runtime.py and workflow.py Git blob hashes checked against the parent. Seven new deterministic tests use scripted responses and mocked telemetry/simulator; no real inference or real tool invocation.
Before patch: 3/7 PASS, 4/7 FAIL.
After patch: python -m unittest test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
106 tests in 1.040 s, OK. Includes ordered completion, exhaustion with and without partial progress, malformed single/multi-step responses and comparator behavior.
Tested Git blobs:
- aml/runtime.py 7b011f6e3bf75d445868a69e8861a399f4832425
- test_aml_workflow_qualification.py a8491f4128b163e9fa0f5a8063db82074299bf82

## Qualification boundary
This is an isolated synthetic runtime correction, not proof of durable restart recovery, live model performance or operational Agent integration. Full historical regression suite and live Windows qualification remain pending. AML-05 registry integrity is the next proposed increment. No changes to main, deployment, production defaults, or external provider calls. Learning OFF; Restricted; Free-only.
