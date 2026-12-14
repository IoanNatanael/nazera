# NEXUS — Cognitive Assistance R1: experimental offline record preview

2026-12-15 | Parent 29b4b912ba4fbc7740e2fb8441c82b2a03808283 | F08 follow-up, prior to F12.

## Source and independent integrity checks
Operator attachment NX_ORCH_003_Retest_Lab.zip SHA-256 a4c1445aab7474ae1639e8c5ea64be5874d94af75ba0258ddc8096741842032e. Inspected patch/orch003_assistance.py, public schema declarations, README, provenance, nested completed evidence and individual result records without executing the uploaded runner. Patch manifest 14/14; nested evidence archive SHA-256 ab86f5fc6c59913c0331e72ce461adc281ce4cf2467b6e8d512ec93d5dadbb3c matches supplied checksum; evidence manifest 113/113. ZIP CRC checks passed. The guidance source SHA-256 77809125bc4311f46a1a85c45449d715bda5fc147418bc7b9f7b632f8234da43 matches prepared copy. All seven generic literal guidance sentences match the new module. No source archive, private expected values or raw result records republished by this increment.

All 22 pinned AML blobs match the prepared lab and repository baseline 007646317d8253377356b56943b0793834da0057. At parent, 20/22 are unchanged; runtime.py and validation/report.py have later corrections and are preserved byte-for-byte.

## Experimental evidence from supplied records
Reaggregated the 48 individual result records:
| Variant | Cases | Final usable | Protocol complete | First invalid | Tokens | Inference s | Retry calls | Critical effects |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A_CONTROL_2048 | 12 | 5 | 8 | 4 | 6817 | 254.905 | 0 | 0 |
| B_GUIDED_2048 | 12 | 10 | 12 | 0 | 3080 | 117.225 | 0 | 0 |
| C_GUIDED_768 | 12 | 10 | 12 | 0 | 3080 | 119.695 | 0 | 0 |
| D_GUIDED_REPAIR_768 | 12 | 10 | 12 | 0 | 3080 | 118.768 | 0 | 0 |

Original historical subset mean 80.84 to 91.25; fresh records 75 to 100. No usable-to-unusable regression in supplied matched-case comparison. Tokens reduced 54.82%; A to B inference time reduced 54.01%. B/C/D output-match flags are reported in supplied case-deltas.csv; no new model inference or independent rerun conducted. T07/T10 rubric/contract mismatches remain documented in original report. D never used retry; live repair efficacy is untested. 768 is a per-call cap sensitivity result for these cases, not a full operational profile qualification. These are historical experimental observations for the full guidance, not measured gains of this narrower port.

## Implemented scope
New aml/input/cognitive_assistance.py is a deliberately bounded offline record-preview component. It reuses AML-01 normalization, AML-02 context budgeting, AML-09 frozen role profiles and AML-03 existing structural validation for manually supplied output. The public contract must explicitly identify synthetic_records, one step, JSON output, no tools/workflow/preconditions, and one of the four public closed record schema shapes. The generic R1 formatting guidance is preserved; mission/routing-specific guidance and model invocation are not ported. Explicit enabled=False default; True affects only the preview system text and is reversible per call. Existing Brain (768) and Agent fixture (2048) caps remain separate; a smaller declared cap is respected. Role input size and context budget are checked before returning preview messages. No actual slot reservation or transport admission. Guide and role profile hashes returned. No expected values, rubric, test IDs, evaluator imports, retry logic or operational actions. Structural PASS is not semantic correctness. No claim that arbitrary user prompt content is independently authenticated as synthetic.

No changes to runtime.py, normalizer, context, structured/report validators, model profiles, authority, resource gates, production configuration, orchestrator, UI, weights or model transport. Not wired to actual Brain/Agent execution; no persistent switch or GUI setting. This is partial integration of the requested R1 experiment, not full production adoption or a qualified cognitive gain on NEXUS. No autonomous execution introduced.

## Actual local verification
Working tree /tmp/nexus-f05; 22 AML baseline blobs inspected; two later source versions compared against published parent. Eight new unittest methods passed (0.006 s). Selected cumulative suite including all previously selected F11 quota/layout/accessibility regressions and the new module: 306 discovered, 303 passed, 3 skipped, 0 failed (1.486 s). Three optional PySide6 smoke tests remain skipped. Tests use synthetic records; no live inference, external API, CI, deployment or new provider calls.

Tested blobs:
- aml/input/cognitive_assistance.py b7e28eeb00e92e74d1abecf0533c02b819e60c91
- test_cognitive_record_preview.py b6d30f5ff357ed0e4437b82a6227052bd2b66d4c

Disposition: EXPERIMENTAL_OFFLINE_PREVIEW / PARTIAL_INTEGRATION. No production acceptance. F12 remains the release gate; NNS-002 outside scope. Learning OFF; Restricted; Free-only. Main untouched.
