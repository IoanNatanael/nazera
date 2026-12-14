# NEXUS — F08 reconciliation: component and historical compatibility evidence
2026-12-14 | Parent 007646317d8253377356b56943b0793834da0057.

## Disposition
F08 deterministic component consolidation: implemented, partial qualification. Do not mark F08 fully accepted. All nine ORNITH-06 increments were reviewed against their source reports. The selected local cumulative suite was independently rerun: 152/152 PASS in 1.112 s before the reconciliation correction. A direct GitHub tree comparison confirmed 38/38 selected source and test Git blob hashes against the local snapshot; not a whole-tree verification.

## Component ledger
| AML | Development result | Remaining qualification |
|---|---|---|
| 01 | Preserve demonstrated catalog normalization | Independent ablation and measured model behavior |
| 02 | Budget reservation and provenance correction | Real tokenizer and context-pressure behavior |
| 03 | Identity, strict response and alias validation | Independent runtime ablation and model repair quality |
| 04 | Honor finalization denial at budget exhaustion | Revised outcome contract; protocol/report distinction |
| 05 | Detached evidence snapshots | Durable storage and conflict adjudication |
| 06 | Snapshot-local repetition and conflict handling | Cross-state/internal reasoning loop evaluation |
| 07 | Restrictive synthetic mandate gate | Independent security review and operational authorization |
| 08 | Unsupported claims and provenance handling | Correct report completeness semantics; model evaluation |
| 09 | Frozen role-specific transport profiles | Adaptive budgets and cognitive strategy evidence |
| 10 | Invalid measurement and unload safeguards | Real Windows RAM/VRAM, single-slot scheduling |

## Historical regression replay
Used two isolated copies of the preserved NLIB archive extraction: untouched AML baseline and the same benchmark/test/config source with common AML Python modules replaced by the current NEXUS snapshot. Discovered 68 historical methods. Excluded ENV-01 because it requires actual Docker execution, previously unavailable. No Docker workload or model inference executed. No alteration to original NLIB archive, test expectations, historical evaluator or scores.

| Test set | Baseline | F08 parent | After reconciliation correction |
|---|---:|---:|---:|
| Selected NEXUS cumulative | — | 152/152 | 157/157 |
| Historical NLIB software checks | 67/67 | 65/67 | 66/67 |
| Docker-dependent ENV-01 | NOT_RUN | NOT_RUN | NOT_RUN |

Historical replay times: 0.202 s baseline, 0.233 s parent, 0.187 s corrected. Corrected NEXUS suite: 1.085 s.

Findings:
1. HRD-04: old assertion expects protocol_completed=True for an unsupported BLOCKED finalization after exhausted retries. Current workflow denies it and does not declare protocol completion. This is a deliberate stricter semantic change, but historical compatibility remains unresolved. The original test is preserved and remains FAIL; subsequent assertions in that method were not reached. A versioned outcome contract and separate regression expectations are needed.
2. REF-04/T30: unintended regression. AML-08 classified omission of auxiliary listing output as an unsupported claim, despite the report containing all required observations. This triggered unnecessary regeneration, consuming the remaining budget. The baseline T30 completed in five calls with 0 interventions; the parent exhausted seven calls. Reconciliation separates omitted auxiliary observations from unsupported claims when the public contract explicitly names required report subjects. Auxiliary omissions remain in the deterministic annex and reduce full evidence coverage. Missing required observations, unsupported explicit claims and fabricated hashes still fail. No extra inference budget or authority is granted. REF-04 passes after correction.

Five new deterministic report tests plus 152 existing methods pass. The original historical test source is unchanged. No claim of semantic correctness from general language heuristics.

## Tested Git blobs
- aml/validation/report.py 9e0304ade00f3b4e35f3021408e4188f1fb4bb49
- test_aml_f08_reconciliation.py 3d39d85be5768830f4290059590ddb8331745173

## Acceptance gates
F08.1 deterministic complements complete with remaining compatibility gap; F08.2 alias/validation separation partial; F08.3 adaptive budgets and reasoning-only repetition not qualified; F08.4 distinct role transport profiles established but cognitive policies provisional; F08.5 matched live Native/Assisted evaluation pending; F08.6 full operational integration not accepted. The fixed Brain/Agent fixture path does not qualify an operational executor.

Next: resolve the versioned HRD-04 outcome contract without reverting the stricter finalization guard; preserve separate protocol, mission, report and authority dimensions. Keep historical evaluation frozen. Then execute only the minimum targeted live Ornith paired checks needed to measure improvements, subject to local availability and operator authority. F09 design may be prepared without production activation; full F08 acceptance requires remaining evidence. No new model search or broad benchmark repetition.

Learning OFF; Restricted; Free-only. Main untouched. No CI, external provider calls, deployment, or operational execution.
