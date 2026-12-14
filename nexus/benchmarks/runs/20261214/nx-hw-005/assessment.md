# NX-HW-004 / NX-HW-005 — CPU Brain and GPU Worker

2026-12-14 | Operator-approved evidence publication; experimental only.

Hardware: i5-12600HX (4 P-cores, 8 E-cores, 16 threads), RTX 3050 Laptop 6 GiB, 24 GB DDR5-4800. llama.cpp b13170, CUDA build; driver 621.47.

## Reproduction profiles

Gemma CPU: use the existing Ollama GGUF path from `ollama show gemma4:e4b --modelfile` (FROM). Server flags:

```text
--alias gemma4:e4b --ctx-size 16384 --device none --gpu-layers 0 --fit off --threads 8 --threads-batch 12 --cache-type-k f16 --cache-type-v f16 --parallel 1 --flash-attn on --host 127.0.0.1 --port 8081
```

Ornith GPU: existing documented Q4-128 profile (port 8080). Both servers manually launched. `py nx_hw_005.py` issues two simultaneous local requests, no code execution or real publishing. Default guard requires 2 GiB available RAM before inference; not a continuous abort guard.

## Results

| Model/profile | Standalone t/s | Dual t/s | Change |
|---|---:|---:|---:|
| Ornith GPU Q4-128 | 26.929818 | 25.829545 | -4.09% |
| Gemma CPU T8/TB12 F16 | 12.695439 | 11.307864 | -10.93% |

Same raw PID explanation prompt, seed 42, temperature 0.1, 1024 generated tokens each, cache_prompt false. CPU standalone: 20 prompt tokens, 92.217745 prompt t/s, 80.580121 s generation, 5.04 GiB working set (operator console). Dual: request overlap 40.099 s; Ornith wall 40.099 s, Gemma wall 90.764 s; initial available RAM 4.28 GiB, minimum sampled 3.879 GiB. 44 telemetry samples: GPU 5111–5113 MiB, max sampled 68.53 C, 89% utilization, 59 W. Both requests OK, stop_type limit (expected fixed-length speed probe).

**Operator explicitly reports browser and NEXUS closed during dual test.** Screenshots show CPU ~61–63%, RAM ~82–84%, GPU 5.0/6.0 GB dedicated and 0.1 GB shared at capture; GPU 55–56 C in screenshots is not peak. CPU speed at capture ~2.38–2.50 GHz; Intel max P-core turbo 4.60 GHz, E-core 3.30 GHz, not all-core sustained frequency. No evidence of frequency headroom or throttling from screenshots alone.

## Disposition

Individual CPU and dual inference feasibility PASS in the tested configuration. Full runtime/browser workload, nearly full contexts, quality, CPU/GPU offload verification and sustained stability remain unvalidated. Individual baselines are single samples and are historical; dual per-request averages are not overlap-only throughput. Prefer preservation over further speculative testing. Learning OFF, Restricted, Free-only, Codex primary, no production activation.
