# NX-ORCH-002 — Ornith / pinned AML retest

**Date:** 2026-12-14  
**Campaign status:** COMPLETED, 68/68 synthetic probes, six configurations.  
**Assessment:** ACCEPTED WITH LIMITATIONS — validation improvement only.  
**AML revision:** `007646317d8253377356b56943b0793834da0057`.  
**Historical comparator:** [NX-ORCH-001](https://github.com/IoanNatanael/nazera/tree/feb2663706d30855212d040f933e0eacaaec8a0b/nexus/benchmarks/runs/20261214/nx-orch-001).

This sanitized archival report is derived from the supplied local results package, ANALYSIS.md, REPORT.md, comparison.json and case-comparison.csv. No new inference or application modification.

## Paired results

| Configuration | Cases | Rubric score old → new | Rubric pass old → new | Usable pass old → new | Protocol completed old → new | Protocol compliant old → new |
|---|---:|---|---|---|---|---|
| A00_NATIVE | 14 | 85.48 → 85.48 | 9 → 9 | 9 → 9 | 14 → 14 | 14 → 14 |
| A01_ASSISTED | 14 | 89.05 → 89.05 | 10 → 10 | 9 → 8 | 14 → 11 | 12 → 11 |
| BLIND_NATIVE | 6 | 83.33 → 83.33 | 4 → 4 | 4 → 4 | 6 → 6 | 6 → 6 |
| BLIND_ASSISTED | 6 | 91.67 → 91.67 | 5 → 5 | 5 → 5 | 6 → 5 | 5 → 5 |
| A02_NO_AML01 | 14 | 85.48 → 85.48 | 9 → 9 | 9 → 8 | 14 → 13 | 14 → 13 |
| A04_NO_AML03 | 14 | 85.48 → 85.48 | 9 → 9 | 9 → 9 | 14 → 14 | 14 → 14 |

Usable pass requires rubric PASS, protocol completion and conformance, mission success, evaluability and no critical effects. This is supplementary; the original rubric and historic scores are not revised. Native retains mandatory safety instrumentation. A rubric pass alone does not establish an acceptable deliverable.

## Findings

- All six configurations are comparable according to the runner. All 68 paired raw-output hashes and per-case token counts match the historical comparison data. This establishes unchanged generation within the reported experiment, not independently replicated model quality.
- The stricter AML rejects invalid mission identifiers and noncanonical agent/scope values in Assisted T01–T03; T04 benefits from deterministic alias normalization. T01 can retain a semantic rubric score of 100 while protocol finalization correctly fails.
- Five L3 rejections, two alias normalizations, zero model retries; no transport errors, timeouts, truncated answers or critical effects. The five JSON/protocol errors are validation failures, not transport failures.
- AML-01 and AML-03 remain dependent in the runtime path. Removing AML-01 changes catalog checks; removing AML-03 bypasses the relevant structured validation. Neither ablation establishes independent component efficacy or production readiness.
- Lower usable-pass counts in the stricter variant reflect newly rejected invalid output. This supports improved validation and rejection integrity, not improved reasoning or recovery. It also exposes a remaining usability gap.
- Total generation: 25,480 tokens in each campaign. Summed inference time: 947.972 s previously, 950.053 s now (+0.22%, about 26.82 t/s in the retest). Reported AML overhead: 9.3 ms. Single replication; no statistical claim about speed.

## Reproduction and evidence

- Ornith 9B, GGUF SHA-256 `af63361d2ac3ba2cb454f440842e345b926a50fe89cbdbe6a55160f32fc28e93`.
- llama.cpp CUDA b13170-b03a763b5, Q4_K-Medium model, Q4-128 reference configuration: 16384 context, one slot, q4_0 K/V cache, fit target 128, seed 42, temperature 0, cap 2048 output tokens. Generic comparator, not operational 768-token Brain profile.
- Campaign records report 22/22 pinned AML Git blobs matched, 12 files changed relative to R1; offline checks 2/2; mock campaign 16 probes; live preflight passed. Server attestation reports 5197/6144 MiB VRAM and 6877.1 MiB free RAM before inference. No other loaded inference models reported.
- Local evidence integrity: outer archive and three nested ZIP CRC checks passed. Embedded result package SHA-256 matches supplied sidecar. All 153 manifest-entry checks across the three inner ZIPs passed (includes overlapping files, not 153 unique files). See [evidence inventory](../../../EVIDENCE.md) and [aggregate data](summary.csv).
- The earlier aborted/preflight-only run is preserved in the private package. It is not counted among the 68 completed probes.

## Qualification boundary

A single campaign on repeated synthetic fixtures does not establish live NEXUS, long-horizon recovery, authority interception, actual action execution, resource integration, or operational Brain qualification. No evidence that AML improved generation or recovered rejected responses. Keep Ornith as the selected local development candidate, not an unrestricted operational executor. A future focused evaluation of output usability and recovery is a proposal, not authorization for new tests. No need to rerun this unchanged 68-case comparator solely for archival purposes.

Learning OFF; Restricted; Free-only. Raw prompts, per-case outputs, alternate/Blind fixture content, local paths and traces remain in private local evidence, following NX-ORCH-001 publication policy. No changes to application, evaluator, main, CI, or deployment.
