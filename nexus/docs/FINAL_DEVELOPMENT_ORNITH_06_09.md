# NEXUS — ORNITH-06.9 / F08: AML-10 resource safeguards
2026-12-14 | Parent 705dba9c6658d27325f4a6262af2f80cba59321d.

## Implemented
Reuse the existing synthetic ResourceOptimizer. Invalid RAM/VRAM measurements (non-finite, negative, nonnumeric or overflow) now return INVALID_RESOURCE_READING. Probe exceptions yield RESOURCE_PROBE_FAILED. A failed unload during model switching returns MODEL_UNLOAD_FAILED and retains the previous logical active model. An absent unload callback no longer produces an unload history entry. Successful callback return is still not independent proof of physical GPU memory release. Missing measurements remain null and permitted in the historical synthetic runtime, not proof of available hardware. The runtime already blocks before any model call when the resource snapshot is not OK.

Existing configured thresholds (1024 MB minimum free RAM, 6144 MB maximum used VRAM), reference Q4-128 hardware profile, frozen role limits, local inference lock, permissions and defaults are unchanged. No physical unload hook added, no automatic fallback or new scheduler; no new model execution routes. The separate NLIB preflight and the direct llama.cpp advisory transport are not modified by this patch.

## Tests actually executed
Working snapshot /tmp/nexus-f05, Python 3.13.5 Linux. Original resources.py, nexus_llama.py, contracts.py, resources.v1.json, profiles.py, runtime.py and workflow test Git blobs checked against remote or previously verified revisions.
Before patch: 8 new methods, 12 failed assertions and 4 errors including subtests, 0.010 s.
After patch:
python -m unittest test_aml_resource_qualification test_aml_role_profiles test_aml_report_qualification test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
152 tests in 1.155 s, OK. In the new synthetic runtime case invalid telemetry produced BLOCKED/RESOURCE_BLOCK before model or simulator invocation. No actual model inference, hardware unload, external API calls or operational tool execution.
Tested Git blobs:
- aml/models/resources.py bea7333c3c99edd5b3475017445821c26692d047
- test_aml_resource_qualification.py 90c2ecfb5be1c191651d9bfd4d39a6662e6aade1

## Limits and next step
AML-10 initial deterministic safeguards only. Physical RAM/VRAM sampling and single-slot coordination on the Windows runtime, cancellation, external client contention and recovery remain unqualified. Existing synthetic model-switch history is logical, not physical attestation; a failed explicit release still propagates its exception. Gemma CPU remains a candidate, not an activated fallback. F08 component pass does not imply full historical regression, protocol/report reconciliation, adaptive budgets, operational Agent integration or release readiness.
Next proposed increment: reconcile F08 component evidence and remaining qualification gates, then address F09 actual runtime resource integration without changing production defaults. Main untouched. No merge, CI or deployment initiated. Learning OFF; Restricted; Free-only.
