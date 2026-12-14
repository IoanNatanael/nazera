# NEXUS — ORNITH-03.2: shared-runtime qualification and evidence
2026-12-14 | Parent 43df90bd0c5928b786de05f2d1815767760a2b17.

## Implementation
Reuse the AML strict JSON parser in the Ornith adapter rather than maintaining a second parser. Reject duplicate content keys and nonstandard JSON NaN/Infinity constants. Reject a server-reported integer completion token count above the requested role cap. Missing or invalid usage is not invented. Optional local diagnostic evidence records the reported alias, termination, requested cap, timeout, observed elapsed transport time, server-reported output tokens (or null), and SHA-256 of returned content. These fields are not proof of the physical model identity or independent token counting.

Add one explicit, tool-free qualification command using the existing Brain advisory contract and existing NX-E2 arithmetic fixture. No new evaluator. At most two sequential calls, with distinct messages and budgets. If the Brain case fails, the second is not run; if the Agent case fails, Brain evidence is retained. The candidate is graded statically, never executed or applied. No live mission registry, dispatch, arbitrary prompts, external provider, implicit fallback, retry or settings change.

## Tests actually executed
Working snapshot /tmp/nexus-f05; original adapter, fixture and fixture-test blobs matched remote parent. Before change: existing 78/78 methods PASS in 1.117 s. After change:
python -m unittest test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
85/85 methods PASS in 1.156 s. Seven new tests. The new suite exercises the actual HTTP client against a simulated HTTP server bound to an ephemeral loopback port, rather than only mocking the transport. Covers distinct requests, invalid advisory output, HTTP failure, partial evidence preservation, missing usage, excessive reported generation, strict JSON and explicit invocation. No real model inference or Windows run.

Tested Git blobs:
- nexus_llama.py e5b47b0d98af7ef2a1a9f89ce8dd01d32db744a6
- nexus_ornith_qualification.py 8ffea49838542218b46149c2b08437bad051a0d1
- test_ornith_pair.py 00b7b0ae778a3e0aa769a15e380c6aa382292bcc

## Next gate
On the operator's Windows machine, with the approved reference llama.cpp server already running and no competing workload, run from the updated nexus directory:
python nexus_ornith_qualification.py --run

This is a manual two-case integration check, not a new general benchmark. Do not equate PAIR_FIXTURE_PASS with operational Agent qualification, full AML qualification, concurrent inference, or proof of context-cache isolation. ORNITH-03 remains partial pending live validation. No runtime activation, main merge, deployment or CI initiated. Learning OFF; Restricted; Free-only.
