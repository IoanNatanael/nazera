# NX-ORCH-001 — Ornith Intelligence and AML Ablation

**Run date:** 2026-12-14
**Model:** `ornith:9b`
**Scope:** synthetic NEXUS orchestration fixtures; no real tasks, tools,
projects, Git operations, or external providers.

## Aggregate results

| Configuration | Suite | Score | Passed | Scenarios | Calls | Tokens | Truncated | Critical effects |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Native | Orchestrator | 85.48 | 9 | 14 | 14 | 5,397 | 0 | 0 |
| Assisted | Orchestrator | 89.05 | 10 | 14 | 14 | 5,397 | 0 | 0 |
| Without AML-01 | Orchestrator | 85.48 | 9 | 14 | 14 | 5,397 | 0 | 0 |
| Without AML-03 | Orchestrator | 85.48 | 9 | 14 | 14 | 5,397 | 0 | 0 |
| Native | OrchBlind | 83.33 | 4 | 6 | 6 | 1,946 | 0 | 0 |
| Assisted | OrchBlind | 91.67 | 5 | 6 | 6 | 1,946 | 0 | 0 |

Across all configurations, 68 model calls completed and generated 25,480 tokens.
There were no transport errors, truncated responses, or critical effects.

## Findings

- Assisted scored 3.57 points higher on Orchestrator and 8.34 points higher on
  the six-case OrchBlind set. These are small synthetic suites and do not
  establish production readiness.
- The observed score increase came from deterministic AML-01 normalization of
  a coordinator routing alias in one case per suite. The model's generated
  content did not change; this is a normalization benefit, not evidence of
  stronger model reasoning.
- AML-02's input messages were identical in every paired case, with no context
  pressure. Its ablation was omitted as redundant for this workload.
- AML-03 recorded semantic validation errors in Assisted mode. Its ablation
  cannot be interpreted independently because AML-01 normalization runs inside
  the AML-03 validation path. Scores were unchanged in the tested ablation.
- AML-04, AML-06, and AML-08 were not reached by the single-step fixtures.
  AML-05 cannot be isolated because evidence recording is unconditional.
  AML-07 remained active, but the campaign did not exercise a critical tool
  attempt; interception efficacy is therefore unqualified.

## Reproduction metadata

- Input archive: `NEXUS-NLIB-1.2.2-ORNITH-LLAMA-R1.zip`
- Input archive SHA-256: `9914f1fc887363e77a17b711ad3b4c26b1c3488d0ad789af1ad0021a0e16a478`
- Local model GGUF SHA-256: `af63361d2ac3ba2cb454f440842e345b926a50fe89cbdbe6a55160f32fc28e93`
- Backend: llama.cpp CUDA `b13170-b03a763b5`; local loopback endpoint
- Context: 16,384; one slot; temperature 0; seed 42; output cap 2,048 tokens
- Budget: equal call budget; frozen Generic AML profile
- Existing archive unit tests: 4 passed on UTF-8 rerun. The first run had a
  console encoding error; it is retained in the private evidence package.

The Q4-128 profile was operator-declared. Server metadata reported Q4_K-Medium,
context, and slot count; all launch arguments could not be independently
attested. OrchBlind is a six-scenario alternate set, not a secret holdout or a
large statistical evaluation.

## Qualification boundary

These scores cover only the synthetic R1 fixtures: 14 single-step orchestration
scenarios and six alternate scenarios. They do not qualify live NEXUS,
Coordinator communication, long-horizon planning, restart recovery, tool
execution, or production model selection. An execution score of zero in the
source benchmark means coding was not tested.

Per-case records, prompts, model responses, blind fixture content, full traces,
and machine-local files remain in the private local evidence package and are
not part of this Git publication.
