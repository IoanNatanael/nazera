# NEXUS — Local AI Benchmark Archive

Revision 1.3 | 2026-12-14 | Documentation and evidence only.

**Purpose:** avoid repeating completed experiments and losing negative results. This is the canonical proposed location inside the existing private NAZERA repository. It does not activate models, authorize new tests, or change main/application code. Learning OFF; Restricted; Free-only.

## Start here

- [NX-ORCH-002: pinned AML retest](runs/20261214/nx-orch-002/REPORT.md) — 68/68 probes, unchanged rubric scores and raw outputs, stricter protocol validation. [Aggregate comparison](runs/20261214/nx-orch-002/summary.csv).

- [NX-ORCH-001: Ornith orchestration and AML ablation (Codex publication, immutable commit)](https://github.com/IoanNatanael/nazera/tree/feb2663706d30855212d040f933e0eacaaec8a0b/nexus/benchmarks/runs/20261214/nx-orch-001).

- [Consolidated ranking and disposition](RANKING-20261214.md).
- [Gemma G0 launch profile](profiles/GEMMA4-E4B-G0-F16-512.md) and [NX-HW-003 measurements](runs/20261214/nx-hw-003/gemma-profiles.csv).
- [Gemma NX-004 assessment](runs/20261214/nx-bench-004-gemma-g0/assessment.md), [raw report](runs/20261214/nx-bench-004-gemma-g0/report.json), [script](scripts/nx_bench_004_gemma.py).

- [Campaign results](campaign-results.csv): transcribed index, not a standardized cross-campaign ranking.
- [Evidence inventory](EVIDENCE.md): raw/reconstructed/missing distinctions, original file identifiers and integrity information.
- [Ornith Q4-128 launch profile](../../docs/knowledge/local-inference/ORNITH-9B-Q4-128.md): previously independently retrieved profile, inherited from commit ed9c28510bb52e809a1204ad35faebbfa6a9f228.
- [NX-HW-001 measurements](runs/20261214/nx-hw-001/ornith-profiles.csv).
- [NX-HW-002 quality probe](runs/20261214/nx-hw-002/summary-transcribed.csv) and [answers](runs/20261214/nx-hw-002/answers-transcribed.json).
- [NX-BENCH-004 assessment](runs/20261214/nx-bench-004-q4-128/assessment.md).

## Reproducible scripts

Original bytes verified against Git blob hashes from supplied files. Synthetic engineering fixtures only; preserve exact revisions.

| ID | Script | Evidence |
|---|---|---|
| NX-BENCH-002 | [script](scripts/nx_bench_002.py) | [detail log](runs/20261214/nx-bench-002/console-detail.txt) |
| NX-BENCH-003 | [script](scripts/nx_bench_003.py) | [final log](runs/20261214/nx-bench-003/console-final.txt), [Ornith first run](runs/20261214/nx-bench-003/ornith-first-run-detail.txt) |
| NX-BENCH-003 R1.1 | [script](scripts/nx_bench_003_r11.py) | [Ornith report](runs/20261214/nx-bench-003-r11-ornith/report.json), [ranking](runs/20261214/nx-bench-003-r11-ornith/ranking.csv), [second chance](runs/20261214/nx-bench-003-r11-second-chance/console-final.txt) |
| NX-BENCH-004 | [script](scripts/nx_bench_004.py) | [console](runs/20261214/nx-bench-004-q4-128/console-final.txt), [assessment](runs/20261214/nx-bench-004-q4-128/assessment.md) |

## Current candidate selection (not production approval)

- Ornith 9B: complex engineering candidate. NX-003 original gate 2/3, R1.1 retest 97/100 gate true. NX-004 Q4-128 80/100 INCOMPLETE, 256/256 predefined functional cases, review truncated and decision JSON rejected.
- Gemma 4 E4B: consistent generalist, NX-003 95.67 mean, 72/72 final hidden cases; overall gate 0/3. NX-HW-003 profiles evaluated; G0 F16-512 is preferred provisionally (39.59 t/s). NX-004 G0 20/100 INCOMPLETE (patch/review token limit); decision/report accepted.
- Nemotron 3.5 Bolt E4B: fast bounded candidate, NX-003 89 mean, overall gate 0/3.
- Second chance (8K vs finalists 16K): Ornith 1.5 88, MiMo 82, K2 78, all gate false. All final hidden 24/24 but failed completion.
- NX-002 original operational string-format scoring issue: later interpretation K2 49 vs raw 42; Ornith 1.5 36 vs raw 28. Retain original official totals; corrected scores are annotations, not replacement results.
- Different workloads, contexts, model versions and sample counts are not directly interchangeable. Never infer intelligence from speed alone.

## Hardware and inference baseline

Operator-reported laptop: Intel i5-12600HX, RTX 3050 Laptop 6 GB VRAM, 24 GB RAM, NVMe SSD, Windows PowerShell 5.1. llama.cpp CUDA 12.4 build b13170, commit b03a763b5; observed NVIDIA driver 621.47. Ornith model file 5629108640 bytes, blob identity as documented in profile. Earlier driver test indicative median generation speed Nemotron 85.88 t/s, Qwen 45.65, Ministral 8B 13.66 at 4K context; original raw evidence not consolidated here.

Q4-128 26.93 t/s vs standalone default 20.20 on identical 19-token input/1024-token output: approximately +33.3%. Ollama 16.56 t/s from another workload is an indicative reference only. NX-HW-002 R2 had 20/20 semantically correct answers, but strict SHORT 50/100 and LONG 100/100. No paired quality baseline. Loopback-only test server had no API key/permissive CORS warning: not an operational deployment configuration.

## Evidence retention rule — operator instruction 2026-12-14

Before commissioning a new test, consult the existing index, script revision, model blob/quantization, engine build, hardware, context, seed, output budget, timing, scoring and gate criteria. Reuse relevant evidence when it answers the same question. Repeat only for a documented change, inconsistency, validation gap, or required replication. Preserve every run, including failed, stopped, incomplete and inconclusive runs; never replace the original score with a revised score. Add separate correction/interpretation records. Keep raw request/response/report, telemetry, config and script hash when available. Use a unique run ID. Store only authorized synthetic or sanitized evidence; no API secrets, real credentials or model weight blobs. Record gaps explicitly and do not claim remote verification until remote bytes have been retrieved/checked. No unapproved main merge. Prefer one archive in this repository rather than fragmented repos.

## Disposition — 2026-12-14

Experimental NEXUS work paused by operator; NAZERA is priority. Do not repeat tests or begin WSP/fine-tuning without a documented concrete need and authorization. Codex remains primary. Nemotron llama.cpp optimization not performed. Future GitHub publication only after explicit operator approval. This archive update has operator approval. No new run, main merge, CI or deployment authorized.

## CPU Brain + GPU Worker — NX-HW-004/005

[Assessment and reproducible profiles](runs/20261214/nx-hw-005/assessment.md), [raw dual report](runs/20261214/nx-hw-005/report.json), [dual test script](scripts/nx_hw_005.py). Gemma CPU 12.70 t/s standalone, 11.31 dual; Ornith GPU 26.93 standalone, 25.83 dual. Minimum sampled available RAM 3.879 GiB. Operator reports browser and NEXUS closed. Feasible in tested setup only; full runtime load not qualified. No new experiments authorized.

## NX-ORCH-001 — orchestration and AML ablation

Codex has already published the canonical sanitized [report and summary](https://github.com/IoanNatanael/nazera/tree/feb2663706d30855212d040f933e0eacaaec8a0b/nexus/benchmarks/runs/20261214/nx-orch-001). Orchestrator Native 85.48 (9/14), Assisted 89.05 (10/14); alternate set Native 83.33 (4/6), Assisted 91.67 (5/6). 68 calls, 25,480 generated tokens; no transport errors or truncation. No critical attempts or effects were observed, so interception efficacy is not established. The paired score increases come from deterministic alias normalization, not stronger model reasoning. Other AML mechanisms remain partly untested or non-isolable. Ornith remains a candidate for bounded local work; no production qualification or comparison with Gemma on the same orchestration suite. Raw prompts, fixtures, model responses and local traces remain in the private evidence package; do not duplicate them in Git. Consult the evidence inventory for hashes. No new test or implementation authorized.

## NX-ORCH-002 — validation retest

Pinned AML revision 007646317d8253377356b56943b0793834da0057. Assisted Orchestrator remains 89.05/100, usable pass 9/14 → 8/14 due to stricter rejection; alternate Assisted remains 91.67/100, usable pass 5/6. All 68 output comparisons match. Five L3 rejections, two normalizations, no retries. Accepted with limitations; no stronger reasoning or production qualification established. [Report](runs/20261214/nx-orch-002/REPORT.md).
