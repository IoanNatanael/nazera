# NICE 0.6 — Adaptive Model Intelligence (initial release)

Baseline: `NEXUS-NICE-0.5-full.zip`. The cumulative patch includes NICE 0.1–0.6. Back up the existing project, close NEXUS, extract over its source tree, and retain your local databases/configuration. No additional dependencies.

## Model-aware tool-free chat

For each non-arithmetic tool-free chat/document/vision request, NEXUS reads the selected model's `/api/show` metadata via the existing Ollama endpoint. No automatic model selection, download, or permission changes. The model's reported language context (architecture-specific key) caps the existing 8192-token maximum; missing or invalid metadata uses the previous default. A declared lack of thinking omits the native `think` parameter, while HIGH still uses the separate tool-free review. Unknown capabilities retain the previous compatibility retries. Model metadata describes declarations, not actual reasoning quality. `native_thinking_request` denotes the requested policy, not the actual fallback used by Ollama.

The input estimate uses UTF-8 bytes / 3, overhead per message and an allowance per image. It is not a tokenizer, not a hard upper bound, and cannot guarantee that Ollama did not truncate input. The output budget is capped at 512 tokens for a simple greeting, 1024 for other Instant, 1536 for Low, 2048 for Medium and 4096 for High; each cap is reduced based on the estimated free context, with 128 tokens reserved. If fewer than 128 output tokens remain, NICE rejects that inference rather than trimming the request. The HIGH review uses its own context estimate and output budget. Explicit incomplete replies (`done: false`), length termination, and reported near-limit contexts are not accepted as complete. A failed review remains unconfirmed. Token budgeting is not hardware VRAM/RAM measurement or a full system-wide scheduler. The existing in-process inference lock is preserved; it is not a cross-process lock. The new policy applies to tool-free chat only, not the autonomous mission runner or protected file-tool runner. The stricter JSON reviewer parser applies to both where the common review function is used.

## New explicit chat commands

- `/profil-model`: read the selected model's declared capabilities and context, parameters and quantization from metadata. Does not generate a model response. Missing data are marked unknown.
- `/verifica-json {"x": 1}`: validate the literal JSON supplied in the message without inference or tools. Reject duplicate keys, nonfinite numbers, trailing content, over 32 KiB and nesting over 64 levels. This is syntax/format validation, not semantic truth. Commands require no attachments and do not read workspace files. The HIGH structured-review parser also rejects ambiguous JSON.

The file approval, backup and restore logic is unchanged. No new file writes, shell commands or desktop automation tools were added. NICE 0.4 file operations still require explicit user approval; work on real PC data is not qualified yet.

## Optional benchmark for final qualification

Close NEXUS and ensure no other local Ollama workload is running. From the project folder run, for an already-installed local model:

```
python nexus_nice_benchmark.py --model gemma4:e4b --run
```

Use the exact name reported by `ollama list`. The command does not download models or switch models automatically. It uses the configured default loopback Ollama endpoint, no files from the user's workspace and no conversation history. Select an actually local model, not an Ollama cloud-backed model. Output is a JSON report to stdout (case ID, domain, arm, correct, error, wall time and bounded response). Eight fixed public probes: four arithmetic, two logic, two literal data-reading. Baseline is one direct inference using the same model with high requested and a concise system prompt; assisted arm uses NICE HIGH including exact arithmetic. Both use the new token policy. Strict grading requires an exact bare answer (or NICE canonical arithmetic output); extra prose can fail even if correct. Uncertain or unreviewed output fails. Alternating arm order reduces but does not eliminate warm-up bias. No model judge. This is a tiny fixed smoke benchmark, not a blinded, statistically meaningful measure of general intelligence, engineering, vision, real file work, or safety. No real-model benchmark was run in this release. To compare models, run the command separately for each model, retain output, and later use a larger held-out suite.

## Tests and limitations

`python -m unittest -v test_nice_adaptive` runs the 17 new offline tests. Two new Qt integration checks require PySide6 (not available in this environment). See `TEST_RESULTS_NICE_06.txt` for the selected 174-test suite and exact setup. No real Ollama, Codex CLI, Windows or Qt qualification. Selected regression suite is not every test in the repository. No new OS sandbox, no adversarial filesystem guarantees, no calibration of confidence or native thinking capability on actual hardware. Context and output estimates, timeout and cancellation remain bounded best efforts; the same model may approve a wrong answer. Do not equate passed tests with measured model intelligence.
