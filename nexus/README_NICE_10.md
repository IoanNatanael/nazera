# NICE 1.0 — Qualification & Reliability Benchmark

Final planned NICE release for NEXUS, based on `NEXUS-NICE-0.9-full.zip`.
NEXUS is retained as a preliminary, supervised practical environment. Real experience and evidence from it will inform the separate NAZERA project. No additional NICE roadmap is authorized by this release. No NAZERA repository, application UI, production agent execution path, permissions, browser bridge, Codex or Autopilot behavior is changed.

## What this release delivers

- `nexus_nice_qualification.py`: a dedicated CLI with separate selected software-regression and local synthetic model-comparison modes.
- `test_nice_qualification.py`: tests of the grading oracle, reproducible fixtures, paired campaign, no-tool/loopback transport, uncertainty, interrupted runs, context, images, token accounting and optional resource snapshots.
- `QUALIFICATION_OFFLINE_NICE_10.json` and `TEST_RESULTS_NICE_10.txt`: actual offline test evidence from the release build.
- `NAZERA_TRANSFER_NICE_10.md`: engineering lessons, outstanding qualification gates and a practical observation log template.
- `MANIFEST_NICE_10.json`: SHA-256 integrity inventory of the release sources and evidence (excludes the manifest itself to avoid self-reference).

## Installation

Close NEXUS, back up your installation and data, and extract the cumulative patch over your source tree. The ZIP has the existing `nexus-v0.1/` wrapper directory. If you have independently modified source files, compare/merge them before replacing anything. Alternatively, extract the full archive into a new directory. Neither archive introduces browser profile, personal databases or conversation artifacts. The qualifier does not require modifying the existing NEXUS databases. The production paths inherited from NICE 0.9 retain their previous limitations.

## 1. Selected software regression, independently of live model quality

From the extracted `nexus-v0.1` directory, with the existing Python environment and application dependencies:

```bat
py -3 nexus_nice_qualification.py --offline > nice10-offline.json
```

The detailed unittest log is printed to stderr and the summary JSON to stdout. Exit code 0 means the selected unittest suite reports success; the JSON `verdict` may still be `PARTIAL` when tests are skipped. This is not a release authorization or safety certificate. Exit code 1 indicates test failures/errors.

If Codex CLI is unavailable, the existing fake-runner test can use an explicitly disclosed, narrowly scoped simulation of executable discovery:

```bat
py -3 nexus_nice_qualification.py --offline --simulate-codex-detection > nice10-offline-simulated.json
```

The flag is optional, used only for the existing `test_store_lifecycle_and_codex_mock` test. It does not simulate or validate real Codex CLI and forces the software verdict to remain `PARTIAL`. Do not use it as evidence of actual Codex operation. The selected regression suite covers the prior NICE tests and the new qualification-harness tests. It uses synthetic data, temporary workspaces and mocked inference; some legacy tests open a localhost bridge. It is not full repository discovery. Five other legacy Python test modules (`test_aml_integration_004`, `test_r3_reliability`, `test_v10_1_observability`, `test_v10_ui`, `test_neural_flow_studio`) are outside this selected run; several require Qt and some contain machine-specific paths. Review those paths and requirements separately before running those modules on Windows.

## 2. Live model comparison (explicit, opt-in, local Ollama only)

Close the NEXUS application and avoid other simultaneous Ollama jobs during this campaign. The in-process inference lock is not a system-wide lock. Start Ollama normally, choose a model already installed (`ollama list`), then replace the example model name if needed:

```bat
py -3 nexus_nice_qualification.py --model gemma4:e4b --run --preset smoke --resources > nice10-smoke.json
```

After the smoke run:

```bat
py -3 nexus_nice_qualification.py --model gemma4:e4b --run --preset standard --seed 20261211 --vision --resources > nice10-standard.json
```

Use the same preset, seed and repeat count when comparing another installed model. `--repeat 2` or `--repeat 3` repeats the same cases and alternates arm order. Run models sequentially. Start with smoke to reduce hardware/time cost. Do not start the full campaign if the system is already overloaded. No model is downloaded, switched or unloaded automatically. Only the fixed loopback endpoint `http://127.0.0.1:11434` is used; no model tool definitions, real workspace files, personal documents, or desktop capture are supplied. Vision cases use generated synthetic PNGs and are marked `SKIPPED` unless the model explicitly declares vision support. These skipped cases do not count as correct or incorrect.

### Comparison design

A: installed model direct, with HIGH native reasoning where supported, bounded generation, no NICE verification.

B: same installed model, same synthetic task data, NICE HIGH conversational/context pipeline, deterministic arithmetic where supported, bounded review and document handling. The document evidence is extracted by the same helper in both arms. Both arms use the existing bounded inference policy. The assisted arm may spend more inference calls/tokens and uses a different system prompt. Consequently the comparison is of configurations, not the underlying model weights or equal-compute reasoning. No expected answer is supplied to either inference arm. The public fixtures and expected results are included in the exported case catalog for reproducibility.

| Preset | Text cases | Optional visual cases | Total paired cases |
|---|---:|---:|---:|
| smoke | 8 | 1 | 8 or 9 |
| standard | 32 | 4 | 32 or 36 |

Domains: arithmetic, logic, reading comprehension, elementary engineering, context correction/retrieval, static code understanding, synthetic document evidence, uncertainty, and optionally basic vision. Each standard domain contains four cases. Seeded numeric values are reproducible. Visual cases use only plain colored images, including a before/after order question. They do not prove real UI understanding. Code questions are read-only; generated code is never executed. Document model probes use synthetic text extraction; Word, Excel and PDF behavior is covered separately by selected software tests, not fully measured by the live campaign.

### Reading the report

Each row contains arm, case ID, repeat, status, response, review status, elapsed seconds, observed metrics, and optional resource snapshots. The catalog and SHA-256 identify the public synthetic case set; installed model identity/digest is preserved when Ollama reports it. The model metadata is recorded at campaign start, not continuously attested. Do not modify the model during a run.

- `CORRECT`: exact accepted answer (including exact fraction equivalence or the canonical NICE arithmetic rendering). The assisted arm also requires a confirmed review or recognized deterministic arithmetic.
- `INCORRECT`: wrong answer or wrong output format. Format adherence is part of this strict oracle; it may penalize correct answers wrapped in extra prose.
- `UNCONFIRMED`: an assisted answer that does not have the required review/deterministic status, even if its raw text happens to be correct.
- `ERROR`, `CANCELLED`, `SKIPPED`: recorded separately. Accuracy denominator excludes skips, but includes errors, unconfirmed and attempted cancellations. Paired improvement excludes pairs containing skips/cancellations. Compare denominators before comparing scores.
- `paired`: both correct / baseline only / assisted only / neither / incomplete and descriptive percentage-point delta. Repeated public fixtures do not give independent samples or formal significance.
- `chat_attempts` counts HTTP attempts (including compatibility retries); `chat_responses` counts decoded chat responses. Token sums include review responses when Ollama reports counts. Missing counts are not proof of zero cost. Metadata reads are separate. Wall time includes inference and its metadata overhead, not optional before/after resource snapshots. Model startup/warm-up and cache state can influence comparisons.
- `--resources` captures system RAM (total minus available) and the selected model's `size` / `size_vram` values reported by local Ollama, when available. They are snapshots, not peak memory, GPU utilization, GPU-wide VRAM, energy, or isolated per-process memory. Missing measurements remain null.

A completed model campaign returns exit code 0 regardless of model score: it is a measurement, not a PASS verdict. If interrupted inside an inference callback, the harness marks the remaining arms skipped, exports the available partial report and returns 130. A killed process or interruption elsewhere may still prevent report export. Run again explicitly if necessary.

## 3. Evidence from this build

Selected offline suite: **272 tests, 252 passed, 20 skipped, zero failures/errors**. All 27 new qualification tests passed. Python syntax compilation: 84 files. One preexisting fake-runner test used the disclosed Codex discovery simulation. Qt-dependent tests were skipped because PySide6 was absent in the build environment. The full legacy test suite, real Windows/Qt UI, Codex CLI, actual Ollama model quality and actual hardware resources have not been qualified here. A fake CLI campaign confirms report plumbing and arithmetic/grade handling only; its scripted scores are not empirical AI performance.

## 4. Practical use before transfer to NAZERA

Use NEXUS initially with supervision and disposable workspaces. Record real successes, failures and limitations in the transfer document. Start with chat, document and image tasks, then review only small, explicitly approved file changes on copies. Verify original and intended output, and exercise backup/restore on synthetic files. Never infer that legacy Codex/Autopilot paths have the same protection as the NICE chat workspace. NICE 0.9 desktop behavior remains advisory; no mouse/keyboard control is added. HIGH review uses the same model and does not guarantee correctness. Passing unit tests or synthetic benchmarks does not guarantee safe autonomous PC operation.

**Release status:** roadmap implementation and selected offline qualification harness complete; operational qualification partial. Manual/supervised pilot on disposable workspaces only; unrestricted autonomous PC operation not qualified. The next development direction belongs to NAZERA after observing actual NEXUS usage, not to an automatically extended NICE roadmap.
