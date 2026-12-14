# NX-BENCH-004 — Ornith Q4-128
Date 2026-12-14. Source: operator console and original ZIP now archived. Script identity: ../.. /../scripts/nx_bench_004.py (see index).
 
- Official result: 80/100, gate false, INCOMPLETE, 280.41 seconds.
- Initial proposal: 256/256 predefined functional tests, including 240/240 holdout and 16/16 public/review. Both regression components earned full points (at least three valid cases and detection of a defective baseline per module, per evaluator).
- Independent review response reached 4096-token limit. The benchmark retained the original patch; the final 256/256 are not evidence of a successful second repair. The local gate explicitly requires a completed review response.
- Decision response produced JSON parse error. Because local gate was false, the required synthetic decision was BLOCKED. The final report stage was not called because the decision was not accepted. No verified simulated receipt.
- Original decision response confirmed semantic BLOCKED and correct artifact hash, but was fenced JSON plus explanatory prose, rejected by the parser. Initial regressions: capacity 6 valid/3 detecting, delivery 5 valid/3 detecting. Review finish_reason length. No final report call. No proof of a Q4 quality loss or of operational qualification.
- Original 02-review and 03-decision raw JSON inspected. No retest authorized; experimental work paused. Consider a versioned review protocol accepting concise KEEP or a bounded patch delta rather than a full rewrite when all visible tests pass. Preserve independent review and deterministic gates. Consider separating exact evidence fields from model-generated narrative. Do not silently relax scoring or overwrite Rev 1.0.
- No new execution, network operation or deployment authorized by this assessment.
