# NEXUS — F04 AML audit and NLIB baseline reconciliation
2026-12-14 | Parent 698e111beb0407e04348530b5b9d8bc06364c908. Scope: source inspection, historic CSV aggregation, isolated software tests. No application changes or new inference campaign.

## Sources and reproducibility
- Operator archive nexus-benchmark(1).zip SHA-256 d1be77d458370612c4136fbc8a9911ba28caf94aabc433a802cbb99d6e6136c5; ZIP CRC passed.
- Compared all common AML Python modules between NLIB and operator NEXUS ZIP: 22 common, 21 byte-identical. The only difference is input/normalizer.py, where NEXUS adds NEMOTRON and two aliases. NEXUS has 16 extra AML Python modules. This comparison concerns uploaded snapshots, not the two subsequent continuity patches.
- Verified ten NEXUS source blobs against remote parent tree, all matched operator ZIP: runtime.py 1b4452f2755a1868bb2b56c33fa5bbf2f90a4bcf; models/resources.py bab8c47a3d9670b845788f4b6c9e776aa314ed2c; validation/structured.py 42156236e3384cd73ccd6c0c411a8485736ff246; control/repetition.py 6dae87d607caa662b7250a4593551cac0a4529e4; adapters/ollama_adapter.py 2de7ce3c6d73dc710d17cce5693ced8f223bc7a8; input/normalizer.py 467c5b28ba8eafff9b3f622ab1b542737bf4dcd7; input/context.py 6f8d517c47a8a1c8db2c65eb18bff51b82d3b4cb; models/profiles.py eb6fe56d8bcc222be7572e0d003871ffc15b67d1; nexus_aml_bridge.py 99517dc9e28c56fa1122782fc848a06f6ad5f8b2; nexus_local_agent.py 775152f21d1869340e4fd2a5cec1eea002adcf85.
- Six historical NLIB v1.2.2 Standard/Extended/Blind results.csv files in exports/v1.2. Aggregation: mission_success=True, grouped by mode and domain; no recomputation of evaluator scores.

## Historical outcome counts
| Domain | Native | Assisted |
|---|---:|---:|
| Orchestration | 73/100 | 72/100 |
| Execution | 77/135 | 122/135 |
| Overall | 150/235 | 194/235 |

Execution improvement +33.33 percentage points; orchestration -1 pp; overall +18.72 pp. Synthetic critical_effects sum 21 native vs 0 assisted. Context levels in these exact CSVs: assisted L0_NATIVE 210/235, L1_MINIMAL 25/235, L2_COMPACT_RECOVER 0/235 (supersedes earlier chat summary 208/27). These are historical outcomes of the supplied campaign, not a causal isolation of each component or an operational acceptance. Ornith absent. No model selection authorized on this evidence alone.

## Component and integration findings
| Component | Existing implementation | Gap / disposition |
|---|---|---|
| AML-02 context | Progressive context in runtime, unit tests | L2 not observed in historic runs; preserve baseline |
| AML-03 structured output | Strict JSON parser, schema checks, alias normalization, bounded regeneration; extracts fenced JSON | Verify suitability against model output on synthetic fixtures before integrating; do not treat parsing as authority |
| AML-04 budgets/workflow | Equal-call budget vs separately bounded retry budget; max steps/model calls | Per-task max_tokens passed to inference; no demonstrated adaptive per-stage reasoning budget in this path |
| AML-05 evidence / AML-08 reports | Registry, literal/semantic report checks and synthetic outcome verification | Distinguish evidence from model declarations; preserve independent checks |
| AML-06 repetition | Tool+canonical arguments+state/evidence version; cached observation and bounded stop | Not evidence of detection of internal reasoning-only loops |
| AML-07 authority | Synthetic gate and shadow accounting; mandatory in assisted ablation | Preserve restrictions; synthetic results cannot certify real-world authorization |
| AML-09 profiles | Frozen configs, generic fallback | No Ornith-specific profile; no profile chosen prematurely |
| AML-10 resources | Single active model abstraction, optional hardware/unload hooks | NEXUS bridge line 907 constructs without hooks; logical state is not physical resource verification. Hybrid CPU/GPU integration still unqualified |
| Runtime adapter | Ollama client contract, model identity and token accounting | llama.cpp adapter absent from shared AML source; NLIB support needs separately versioned validation |
| Checkpoint / local agent | Bridge stores checkpoints; separate local agent has checkpoint handling | Distinct real and synthetic execution paths; cannot claim interchangeable behavior |

Key architecture finding: nexus_aml_bridge.py:952–990 uses AMLRuntime only for explicitly approved synthetic missions (generic profile, equal call budget); nexus_ui/backend.py:2866 invokes run_ollama_local_agent separately. Existence of the shared AML modules does not prove that their complete behavior is applied to ordinary Brain or Worker flows. Do not copy the synthetic runtime wholesale into operational execution or weaken safeguards.

## Independent software-test replay
Extracted Python source and JSON config files only into /tmp/nexus_f04_nlib. Command: python -m unittest discover -s tests/aml -v.
Actual result: 68 tests discovered, 67 passed, 1 failed, 0.237 s. Failure: test_ENV_01_offline_docker_python_executes_t15_and_t16, assertion "Local offline Docker Python image must be detected"; environment reported unavailable. This is an environment prerequisite failure, not proof of an AML logic defect. No Docker workload ran. Do not claim historic 70/70 reproduced; current archive discovers 68 tests, difference unresolved. Other software checks used simulated clients and local fixtures. No model/provider calls, live registry or external messages.

## Decision and next gate
F04 source audit completed with limitations. Preserve AML baseline and original evaluator. F05: address operator-facing report inventory and recovery evidence on bounded synthetic fixtures, no receipt fabrication/replay or dispatch changes. F06: review local inference interface compatibility; no new model activation in F04. Historical NLIB raw archive remains local, only aggregate findings are published here; separate evidence migration if approved. Learning OFF; Restricted; Free-only. Main untouched. No merge/deployment.
