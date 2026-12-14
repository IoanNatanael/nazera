# NEXUS — Ornith role separation and qualification criteria
2026-12-14 | Parent 1ae6dc44196e1be890c3253e98a668563171ff0a

## Decision and scope
Operator previously approved Ornith as primary local candidate for Brain and Agent. The tester's subsequent recommendation supports this development decision, not production activation. Retain the single physical llama.cpp model and distinct logical roles. Codex remains the primary external executor. No additional general model comparisons are required at this stage.

## Reference configuration
Preserve the documented Q4-128 profile (16,384 context, parallel=1, q4_0 K/V cache, fit target 128). Do not increase slot count as part of this increment. Hardware feasibility of a separate Gemma CPU server does not establish full-runtime qualification.

## Role contracts proposed for qualification
| Aspect | Brain | Agent |
|---|---|---|
| Context | Operational metadata and explicit operator question | Isolated synthetic task input |
| Output | Validated advisory recommendation | Candidate task result for review |
| History | Separate Brain session | Separate task session |
| Initial output budget | Existing 768 cap; evaluate 512–2,048 only if justified | Evaluate 2,048–4,096 on inert fixtures |
| Authority | Advisory only on experimental route | No expansion of existing approval or tool permissions |
| Runtime | Shared single slot | Shared single slot |

The current source at the parent has a fixed 768-output-token limit, a nonblocking in-process lock, cache_prompt=false and a 120-second HTTP timeout. These are verified by reading nexus/nexus_llama.py (blob a4370744fd08cb9bb063ab9853aa01c9d480424e). The existing ORNITH-02 report documents manual Brain selection only. No Agent integration or separate role-session qualification has yet been established.

At observed 26.9 generated tokens/s, 4,096 generated tokens alone would require about 152 seconds, before prompt processing. Do not copy the existing 120-second request timeout into a longer-output qualification without measuring appropriate limits. An HTTP timeout is not equivalent to an overall mission budget. A shared lock only serializes callers within the same process, not all clients of the server.

## Next acceptance gates
- Verify live manual Brain advice against the exact Windows server and report actual observed model alias, termination and output format. No real project actions.
- Exercise role separation with inert local task fixtures; no real tools or external targets. Test history boundaries, busy behavior, cancellation and absence of implicit fallback.
- Run deterministic AML component tests before new model inference: context selection, schema validation, evidence conflict, bounded repetition, simulated denial and incomplete report. Preserve historical evaluator and scores.
- Keep production defaults and current dispatch/approval behavior unchanged pending qualification. No autonomous execution qualification is inferred.

## Evidence boundary
Tester feedback and earlier benchmark results are the basis for this plan; no new model tests, runtime code changes or live server checks were performed in this increment. Learning OFF; Restricted; Free-only. Main untouched. No merge or deployment.
