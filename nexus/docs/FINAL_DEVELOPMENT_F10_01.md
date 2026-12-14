# NEXUS — F10.1: executor evidence inventory and offline readiness traceability
2026-12-14 | Parent 5a8ff0c4e5a10b4b20b3b329e86ddcba2a234989.

## Evidence inventory
Distinguish operator preference from technical qualification and current availability. No new executor activation or automatic routing.
| Candidate | Designation | Evidence and qualification boundary |
|---|---|---|
| Codex | Primary external executor, operator policy | No fresh availability, quota or operational qualification performed here. |
| Ornith 9B / llama.cpp | Primary local candidate for Brain and Agent | F06–F09: manual advisory route, inert static fixture, simulated transport and resource checks; operational Agent and live Windows qualification outstanding. |
| OpenCode + Gemini | Alternative external candidate | NX-E19 technical 92/100; 13/40 requests, 130.652 s, 15/15 tests, 3280 independent combinations, 43 regression tests reported. Public authorized fixture only; real coordinator receipt absent; partial operational acceptance. |
| Gemma CPU | Optional local candidate | F09.5 diagnostics prepared; NX-HW-005 dual feasibility only, with browser and NEXUS closed. Placement and full-runtime qualification pending. |
| Nemotron / Ollama | Existing alternative local paths; Ollama compatibility fallback | Existing implementation evidence is not current operational qualification. No new activation. |
| NVIDIA, Groq, OpenRouter and direct Gemini | Existing offline response-review labels | Static fixture review cannot establish runtime identity, billing, cost, quota or permission. No provider calls. |

NX-E19 source reopened at baseline 41e4dca0d9b1384a70f63c797f447eac2cc37c28, nexus/benchmarks/runs/20261214/nx-e19/REPORT.md, blob 90c20392ef8afa3a2646f8142e05a45739dd2869. Existing F09.6 report is the local integration boundary. Preserve historical results; do not relaunch NX-E19 or infer receipt.

## Implementation
Reuse aml/provider_readiness.py and existing comparison evaluator. Add schema_version 1.1 and fixture_id to the offline review, submission SHA-256 and expected format per row, plus explicit false provenance_verified and independent_response_verified fields. Missing/unreadable submissions have no hash. Exact-byte duplicates retain the shared-response classification; distinct bytes do not prove independent origin. No response contents, paths, credentials, operational selection or routing added. Static grade and quota semantics unchanged.

## Actually executed tests
Working snapshot /tmp/nexus-f05. Verified original readiness, comparison and qualification test Git blob hashes against published versions. Initial historical provider test run: 31/35 passed, 4 failed at BUDGET_UNAVAILABLE. Local working snapshot lacked config/provider_limits.json; remote tree already contains it. Restored only that file locally from original operator ZIP, verified exact Git blob 81817cb4e70cd706b6d46dacb04ce399962557db. Rerun readiness/comparison/qualification/budget tests: 49/49 PASS. No budget or authorization code changed.
After adding three deterministic tests and traceability fields:
python -m unittest test_f10_readiness_evidence test_provider_readiness test_provider_comparison test_provider_qualification test_provider_budget -q
52 tests in 0.130 s, OK.
Selected cumulative suite (the previous 203 methods plus the 52 provider methods): 255 tests in 1.513 s, OK. Actual local unittest execution; provider transport tests use mocks. Not a complete repository test run or independent reproduction of every previously published claim. No real model calls, credential use, external execution or CI initiated.
Tested new Git blobs:
- aml/provider_readiness.py f155c8d26dedaafe61d621292554a0bf9c70e1bf
- test_f10_readiness_evidence.py efdaea145b3484270a6a974648fa0f25375ce549

## Disposition
F10.1 inventory and offline evidence traceability implemented. F10 operational qualification remains open; F08/F09 outstanding acceptance gates preserved. Next: reconcile existing executor status and evidence presentation, including unknown outcomes and approval boundaries, without adding automatic execution or permitting fallback without approval. F12 remains final release gate. Main untouched. Learning OFF; Restricted; Free-only.
