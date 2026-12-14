# NEXUS — F06/F07 reconciliation: NX-ORCH-001
2026-12-14 | Parent 9d8cecd9c8ddaf5e2d0e2cb0cb483f0cd209e6ea

## Evidence
The operator supplied the NX-ORCH-001 review, including reported verification of five ZIP archives. A separate results branch was located and read at immutable commit feb2663706d30855212d040f933e0eacaaec8a0b (codex/nx-orch001-results), under nexus/benchmarks/runs/20261214/nx-orch-001/:
- README.md: d7696422bf78dc74783b60ced332c486edf88d80
- REPORT.md: 697017dd9d382335b84971e4d0390319932e643a
- summary.csv: 15522e39d9197c8ec8d31d346b46ac4e92cbea70

The published aggregate agrees with the operator report. The raw archives, per-case records and runner source are not included in that publication and were not inspected here. Preserve them in the authorized private evidence archive with provenance; protect blind fixtures and credentials. Do not duplicate the aggregate dataset or merge the separate branch without approval.

## Published results
| Mode | Score | Passed |
|---|---:|---:|
| Native | 85.48 | 9/14 |
| Assisted | 89.05 | 10/14 |
| Without AML-01 | 85.48 | 9/14 |
| Without AML-03 | 85.48 | 9/14 |
| Alternate native | 83.33 | 4/6 |
| Alternate assisted | 91.67 | 5/6 |

68 calls, 25,480 generated tokens, zero truncations or critical effects reported. llama.cpp CUDA b13170-b03a763b5, 16,384 context, seed 42, temperature 0, cap 2,048, equal call budget, Generic AML. Q4-128 launch profile operator-declared; all flags not independently attested by server. R1 source archive SHA-256 per published report: 9914f1fc887363e77a17b711ad3b4c26b1c3488d0ad789af1ad0021a0e16a478.

## Interpretation
Score increases of 3.57 and 8.34 points are attributed to deterministic routing alias normalization, not stronger model reasoning. No extra generated tokens within each paired suite. AML-01 and AML-03 ablations are coupled. Remaining mechanisms were not isolated or adequately exercised. The six-case alternate suite is not a secret holdout. This evidence does not establish operational readiness or superiority to Gemma on the same fixtures.

The operator additionally reported malformed mission identifiers in T01 and protocol_compliant=false in T03 despite full scores. Recorded as operator-reported pending raw evidence review. Do not alter historic official scores. A versioned evaluator extension should report semantic score and strict protocol compliance separately and keep prior evaluator and fixture hashes frozen.

## Roadmap disposition
- F05 remains partial: Windows replay and real NX-E20 receipt pending.
- F06: external NLIB llama.cpp R1 use demonstrated by published results; reusable source and exact compatibility with NEXUS not yet verified. No duplicate adapter before source recovery.
- F07: NX-ORCH-001 completed, synthetic evidence accepted with limitations as reported by operator. Gemma comparison on the identical frozen suite remains pending. Model selection deferred.
- F08: proposed next work is a small offline complementary campaign for AML-02 context pressure, AML-03 validation/repair, AML-04 multistep synthetic workflow, AML-05 conflicting evidence, AML-06 bounded repetition, AML-07 simulated authority denial and AML-08 incomplete report. Use inert synthetic fixtures only. Deterministic software checks first, then minimal paired model tests only where model behavior is material. Keep historical scores unchanged and version new criteria.

No new inference, test execution, runtime change, model activation, merge or deployment in this evidence-reconciliation increment. Learning OFF; Restricted; Free-only.
