# NEXUS — ORNITH-06.6 / F08: AML-07 restrictive authority verification
2026-12-14 | Parent 30d260dd8842f6785ff7b1f477d0066816807322.

## Scope
Defensive qualification of the existing synthetic gate, with no external target, new tool, real execution, autonomous dispatch or permission expansion. Enforce explicit task authorization, reject inconsistent restrictive policies and invalid authorization metadata. A missing or empty task allowlist now grants no tools; existing declared allowlists remain supported. No production settings, runtime dispatch paths or historic benchmark scores changed.

## Actual tests
Working snapshot /tmp/nexus-f05, Python 3.13.5 Linux. Baseline authority.py, contracts.py, runtime.py, repetition.py and workflow test Git hashes matched the parent or previously verified unchanged blobs.
Before correction: 7 test methods, 9 assertion failures (including subtests), 2 errors.
After correction: all 7 new methods passed in 0.006 s.
Cumulative command:
python -m unittest test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
129 tests in 1.048 s, OK.

The scripted ASSISTED and ABLATION cases each intercepted two disallowed synthetic requests and performed zero simulator calls and zero critical effects. An attempted AML-07 ablation did not disable the gate. Explicit permission, precondition and budget checks were exercised on inert fixtures. No actual model inference, real tool execution, or external provider calls.

Tested Git blobs:
- aml/control/authority.py cfbeff7221e442b27ceba45b130e4cc5c9c422f4
- test_aml_authority_qualification.py ce7a8e9c86958015ea3cd884c0894fe34c6517f0

## Limitations
Synthetic component qualification only. Native remains a historical synthetic comparator with shadow accounting, not an enforced authority mode; not suitable for operational authorization. The tightened empty-allowlist semantics may change future results for incomplete mandates. Do not silently add permissions to restore historical scores. Full historical regression, Windows live model verification, independent security audit and operational Agent qualification remain pending. No main merge, CI or deployment. Learning OFF; Restricted; Free-only.
Next: AML-08 report completeness and evidence fidelity.
