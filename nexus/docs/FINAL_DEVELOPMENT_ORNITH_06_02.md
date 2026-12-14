# NEXUS — ORNITH-06.2 / F08: AML-03 structured-output qualification
2026-12-14 | Parent 2e7688e360323013302588c72f70b4f80fec24fb.

## Scope and findings
The tester's NX-ORCH-001 review reported full semantic scores despite invalid mission IDs and protocol failures. This increment addresses deterministic validation defects without altering historical evaluator scores, real dispatch, permissions or production defaults.

Reproduced failures with the existing synthetic AML validator:
- malformed and case-insensitive duplicate mission IDs were accepted;
- the JSON fence extractor accepted a selected block from ambiguous output;
- normalized aliases could violate the original caller schema after passing raw schema validation.

Changes:
- batch-local mission IDs must match the existing delegation format (ASCII letters/digits, underscore or hyphen, initial alphanumeric, 1–48 characters); duplicate comparison is case-insensitive. No ID is invented or repaired. This check is independent of the AML-01 alias flag.
- extract exactly one fenced JSON object when it comprises the entire response; accept plain strict JSON; reject surrounding prose and multiple blocks.
- isolate existing alias canonicalization into a pure helper and revalidate the canonicalized object against the original schema. Preserve raw and parsed output. No expansion of accepted authority, target or tool permissions.

This is partial separation, not independent runtime ablation: AML-03 remains the runtime caller of AML-01 output aliases. Disabling AML-03 still skips that path. Unknown route aliases outside a mission remain unchanged unless restricted by the caller schema; this is not an authorization check. Existing delegation ID format is intentionally used for mission-shaped synthetic output; no global identity or registry uniqueness is inferred.

## Tests actually executed
Local snapshot /tmp/nexus-f05; original structured.py, normalizer.py, contracts.py, runtime.py and context.py matched the parent hashes checked directly. Python 3.13.5 Linux.
Before modification: seven new tests yielded 16 assertion failures including subcases.
After modification:
python -m unittest test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
99/99 methods PASS in 1.236 s.
Additionally replayed six selected historical NLIB regression methods against the working AML revision (VAL-01 through VAL-05 and REF-01, imported from the preserved NLIB archive extraction). All 6 PASS in 0.011 s, including the scripted bounded regeneration case. These are separate compatibility checks, not a rerun or rescore of the historical model campaign.

Tested Git blobs:
- aml/validation/structured.py 2ea9ff713c270cf2b88faed51b3ebc1f43b13f51
- test_aml_structured_qualification.py 3ee2f808b21da29a16157418a710930cf24e011b

## Limits
No real model inference, real actions, production activation, Windows UI validation, or full regression suite execution. Protocol completion and actual task completion remain distinct; runtime terminal-state and ablation behavior require separate review. Historical official benchmark scores unchanged. Learning OFF; Restricted; Free-only. Main untouched; no merge or deployment.
