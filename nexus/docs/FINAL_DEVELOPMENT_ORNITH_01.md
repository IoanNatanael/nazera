# NEXUS — Ornith primary local candidate: first integration increment
2026-12-14 | Parent dd83e136dad8983e277fccd7b83973ee095fb503.

Operator approved Ornith as primary local model for Orchestrator/Brain and Agent, with llama.cpp as preferred local runtime. This is a development selection, not production qualification. Codex remains primary external executor. Generic AML remains the comparison baseline.

## Scope
Add a narrow tool-free local advice adapter and an explicit controller opt-in route. Reuse existing local HTTP transport and inference lock; do not copy the synthetic AML runtime into the operational path. The earlier NLIB R1 runner source is not published in the results branch and was unavailable; this is a small independently tested controller adapter, not a reconstruction or replacement of the NLIB runner. The existing default, UI settings, cloud advice overrides, local agent execution, permissions and dispatch are unchanged. No process startup, fallback, live configuration migration or actual model call.

The route uses the operator-declared alias ornith:9b on 127.0.0.1:8080, a single non-streaming request, 768 output tokens, temperature 0, seed 42, and JSON schema response format. Existing AML semantic validation remains mandatory. Reject unexpected alias, truncated or malformed responses, tool calls and duplicate content keys. The existing local inference lock prevents simultaneous calls in this process. Alias matching is not cryptographic model identity or launch-profile attestation. The 40,000-byte input limit is a conservative input guard, not measured tokenizer context accounting. HTTP timeout is not a full wall-clock deadline. Live compatibility with b13170 and the Q4-128 profile remains to be tested.

API format reference: ggml-org/llama.cpp tools/server/README.md (master; exact installed build not verified).

## Actual offline tests
Local reconstructed F05 snapshot; original nexus_aml_bridge.py, nexus_ollama.py, aml/operational.py and test_brain_operational.py Git blob hashes checked against the parent tree. Extracted AML JSON configuration from operator ZIP. Ran python -m unittest test_llama_brain test_brain_operational test_cco_continuity test_cco_evidence -v.
51/51 test methods PASS in 0.784s. Six new tests cover explicit route, bounded request, malformed outputs, semantic rejection, contention, and transport failure. Mocked inference and synthetic/loopback fixtures only. No actual provider call.
Tested Git blob hashes: nexus_llama.py a4370744fd08cb9bb063ab9853aa01c9d480424e; nexus_aml_bridge.py ada72e503a30b509886c7ec3c431de7bc333a67d; test_llama_brain.py ac4a873a01a05efa75c3d26cba813712af7abbb1.

## Next gates
Validate the exact local server profile and operational advice route in Windows. Add configurable Brain runtime selection with accurate UI/telemetry; only activate after qualification and operator review. Agent integration and separate role contexts remain pending; do not treat the tool-free route as an executor. F08 complementary AML tests and evaluator versioning remain open. No model-specific tuning or change of historic scores. F05 real receipt and recovery qualifications remain pending.
Learning OFF; Restricted; Free-only. Main untouched; no merge or deployment.
