# NEXUS — ORNITH-06.1 / F08: AML-02 context qualification
2026-12-14 | Parent da4411d4c54efcb5dea762e015581509c539921c.

## Scope and findings
The previous shared-runtime qualification remains offline. This increment improves the existing synthetic AML Context Manager rather than creating another component.

Two defects were reproduced deterministically:
1. The minimum usable-budget floor of 128 tokens could accept a nonempty prompt even when the real configured budget minus output reservation was zero or smaller than the estimated input.
2. C2 labeled all non-mandate evidence records as confirmed observations if a caller supplied an unfiltered list. This included model claims and unverified observations. The standard runtime currently supplies the narrower registry.observation_records() list, so this is a defensive consistency correction, not proof of an observed production incident.

The context budget now requires nonnegative integers and computes max(0, total-reservation). The C2 selection now matches the registry's provenance/status filter. L0 native behavior, progressive escalation, the existing estimator and the existing synthetic authority policy are preserved. No new tools or execution routes, no live model call, no automatic dispatch or operational integration changes.

## Tests actually executed
Local snapshot /tmp/nexus-f05; original context.py, contracts.py and registry.py blob hashes matched the parent. ORNITH-03.2 adapter, pair qualification and pair-test hashes also matched the parent.
Before modification, the seven new deterministic tests produced five assertion failures across three methods (including three reservation subcases).
After modification:
python -m unittest test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
92/92 methods PASS in 1.156 s. Seven new methods exercise native context, escalation, L2 compaction, evidence filtering, reservation limits, negative reservation and mandatory-evidence overflow.

Tested Git blobs:
- aml/input/context.py: 9453c53622e1fa1225fffb99098b0580fa5616da
- test_aml_context_qualification.py: 0306ad1121e7da43668af71e3658e3bef92315a4

## Limitations
The estimator is not the llama.cpp tokenizer. The provenance/status filter is not independent proof of integrity or truth. This is a deterministic component qualification, not evidence that Ornith reasons better under context pressure. Historical NLIB evaluator, archive and published scores remain unchanged; this is a new development revision and must not be conflated with historical benchmark runs. Live server validation, full AML qualification and operational Agent integration remain outstanding. Learning OFF; Restricted; Free-only. Main untouched; no merge or deployment.
