# NEXUS — ORNITH-06.5 / F08: AML-06 repetition qualification
2026-12-14 | Parent ace9331e5879330d117aeca7d65bca8c19d5bbb7.

## Findings and correction
The existing guard already reuses one observation and stops further identical requests in the same state/evidence snapshot. It also distinguishes a changed snapshot and preserves permanent refusals across versions. Direct deterministic testing revealed a defensive gap: registering the same key with a different evidence ID or observation silently overwrote the cache. The guard now retains its original entry, marks that exact snapshot conflicting, and returns STOP_LOOP with reason CONFLICTING_SNAPSHOT_EVIDENCE rather than supplying ambiguous cached data. A repeated registration cannot clear the conflict. Permanent refusal retains precedence. Identical registration does not reset the existing repetition allowance.

This is a defensive consistency check, not an observed production incident. The standard synthetic runtime increments state/evidence versions on execution; the conflicting registration was reproduced through the guard API. No change to tool permissions, retry allowance, task budget, production executor or dispatch. A changed snapshot is still evaluated by the existing independent authority/workflow gates; this guard is not an authorization mechanism.

## Actual tests
Working snapshot /tmp/nexus-f05, Python 3.13.5 Linux. Original repetition.py, runtime.py and registry.py blobs matched the retrieved parent hashes.
Before change: eight new tests, three failed assertions across two methods (including subtests).
After change:
python -m unittest test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
122 tests in 1.082 s, OK. In the scripted runtime case, three model responses requesting the identical inert synthetic operation resulted in one simulator invocation, one cached observation reuse and a FAILED/LOOP_ABORT terminal state without protocol completion. No model inference, real tool calls or external provider calls.

Tested Git blobs:
- aml/control/repetition.py 5046d909141884e6ca9f1333befdf94973f33766
- test_aml_repetition_qualification.py 0e2e59e6295c881b72f9185d290d32ae48aa09e5

## Limits
This is snapshot-local repetition handling in the synthetic runtime. It does not detect internal reasoning loops, semantically equivalent arguments, or cycles spanning changing state/evidence versions; existing finite budgets remain in force. No automatic recovery or conflict adjudication added. The existing runtime categorizes STOP_LOOP as LOOP_ABORT; the specific conflict reason is recorded by the existing AML-06 denial telemetry. Full live Windows, operational Agent and historical suite qualification remain outstanding. Historical benchmark scores unchanged. No main merge, CI or deployment. Learning OFF; Restricted; Free-only.
Next: AML-07 independent defensive verification of existing simulated authority denials.
