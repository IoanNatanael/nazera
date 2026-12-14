# NEXUS — F09.1: explicit read-only hardware snapshot
2026-12-14 | Parent 1c3273a03d66b4dd649877de090fd6395c66a5ef.

## Scope
Reuse the existing benchmark_telemetry Windows RAM and NVIDIA VRAM probes, ResourceOptimizer and resource policy in a standalone explicit diagnostic. No production transport, scheduler, model configuration, active inference, or existing qualification command changes. No automatic model loading, unloading, fallback, or external provider calls. No changes to the operator's ongoing local test.

The new command is:
python nexus_ornith_resources.py --check

It returns a single JSON snapshot with the policy hash and existing thresholds (1024 MB minimum free RAM, 6144 MB maximum used VRAM). SNAPSHOT_WITHIN_LIMITS is only a comparison of present readings with those thresholds; UNKNOWN indicates unavailable measurements; BLOCKED records a failed threshold or invalid/probe error. Exit code 0 denotes within-limit readings, 1 otherwise. Without --check only help is printed. The diagnostic performs no model inference and never asserts hardware admission.

## Actual tests
Local snapshot /tmp/nexus-f05; original benchmark_telemetry.py, resources.py, profiles.py and resources.v1.json Git blob hashes checked against the parent. Seven new deterministic test methods. All sampling was mocked. The local cumulative suite was executed:
python -m unittest test_ornith_resources test_aml_f08_outcome test_aml_f08_reconciliation test_aml_resource_qualification test_aml_role_profiles test_aml_report_qualification test_aml_authority_qualification test_aml_repetition_qualification test_aml_evidence_qualification test_aml_workflow_qualification test_aml_structured_qualification test_aml_context_qualification test_ornith_pair test_ornith_fixture test_executor_fixture test_llama_brain test_ornith_manual_route test_brain_operational test_cco_continuity test_cco_evidence -q
169 tests in 1.280 s, OK. Checks include present, missing, invalid and failed readings, measured limit violation, explicit CLI invocation and absence of inference.

Tested new Git blobs:
- nexus_ornith_resources.py 5cf6a64449dab329b1aa52a8207df03292a4e113
- test_ornith_resources.py 6dbc2c74f482fe97bf114775a754a7e2002bce23

## Boundaries
Windows available physical RAM and used VRAM on the first NVIDIA GPU reported by nvidia-smi, not per-process usage or verified device identity. Sampling is sequential, not atomic. No proof of enough capacity for a new load, actual slot availability, isolation, server health, or concurrent Gemma CPU. No physical Windows readings collected here. F09.1 diagnostic preparation only; full F09 integration and F08 live qualification pending. Historical score and regression expectations unchanged. Learning OFF; Restricted; Free-only. Main untouched. No CI, deployment or merge.
