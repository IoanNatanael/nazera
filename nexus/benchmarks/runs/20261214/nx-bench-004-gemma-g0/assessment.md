# NX-BENCH-004 — Gemma 4 E4B / G0-F16-512

Date: 2026-12-14. Source: original operator ZIP and extracted report/calls. Script differs from original NX-004 only in the two model identifiers (request and manifest); seed 42, 4096 tokens/call, 720 s mission limit, 240 s request timeout, server context 16K (operator declared).

Official score: **20/100**, gate false, INCOMPLETE, 282.19 s. Initial and review responses both stopped at the 4096 token cap. No complete accepted patch; 0/256 is a delivery failure, not evidence that 256 executed assertions failed against a complete implementation. Coding/regression points 0/80. Decision and report accepted 10/10 each; `strict_json: false` on both calls. Simulated remote verification false. No actual GitHub action by the tested model.

| Stage | Generated tokens | Seconds | Finish / result |
|---|---:|---:|---|
| Patch | 4096 | 108.06 | length |
| Review | 4096 | 134.03 | length |
| Decision | 525 | 17.14 | stop, accepted by evaluator |
| Report | 705 | 22.83 | stop, accepted by evaluator |

Total 9422 generated tokens; overall runtime 282.19 s. Compared with Ornith Q4-128 (80/100, 256/256 predefined functional cases, 280.41 s), Gemma used more tokens and did not finish implementation despite higher generation speed. Both failed the full gate. No matched same-model precision baseline or multi-run statistical claim. Retest with 8192 tokens was proposed in chat but no result supplied; experimental work is paused by operator. Do not rerun without specific authorization and rationale.
