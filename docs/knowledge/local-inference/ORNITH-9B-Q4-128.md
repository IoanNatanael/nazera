# Ornith 9B — llama.cpp Q4-128

Revision 1.0 | 2026-12-14 | Experimental local inference profile

Status: candidate, not operationally approved. Learning OFF; Restricted; Free-only.

## Reproduce on Windows PowerShell 5.1

Prerequisites: standalone llama.cpp CUDA 12.4 build b13170 (1.1.1-dev, commit b03a763b5) in `$HOME\llama.cpp`; existing Ollama model ornith:9b. Stop any active inference workloads first; do not delete the model.

```powershell
cd "$HOME\llama.cpp"

$line = ollama show ornith:9b --modelfile |
    Where-Object { $_ -match '^FROM\s+' } |
    Select-Object -First 1

$model = ($line -replace '^FROM\s+', '').Trim().Trim('"')
if (-not (Test-Path -LiteralPath $model -PathType Leaf)) {
    throw "Model file not found."
}

.\llama-server.exe `
    -m "$model" `
    --alias ornith:9b `
    --ctx-size 16384 `
    --gpu-layers auto `
    --fit on `
    --fit-target 128 `
    --cache-type-k q4_0 `
    --cache-type-v q4_0 `
    --parallel 1 `
    --flash-attn on `
    --host 127.0.0.1 `
    --port 8080
```

Observed model blob: sha256-af63361d2ac3ba2cb454f440842e345b926a50fe89cbdbe6a55160f32fc28e93, 5629108640 bytes. Blob identity reported by local Ollama path, not independently rehashed. Hardware: RTX 3050 Laptop GPU 6 GB, 24 GB RAM.

## Observations

NX-HW-001, 1024 generated tokens, identical raw completion prompt for standalone profiles, temperature 0.1, seed 42, cache_prompt false, context configured 16384.

| Profile | Generation tokens/s | GPU memory snapshot MiB |
|---|---:|---:|
| llama.cpp standard, fit target 512 | 20.1982 | 4717 |
| llama.cpp Q8 KV, fit target 256 | 24.1675 | 5051 |
| llama.cpp Q4 KV, fit target 128 | 26.9298 | 5200 |
| Ollama, NX-BENCH-003-R11 (different workload) | 16.56 | 4213 |

Q4-128 is ~33.3% faster than the standalone standard profile on this single prompt. The ~62.6% difference from Ollama is indicative only, not a controlled comparison. GPU memory is a device-wide snapshot, not an exact layer allocation or peak.

NX-HW-002 R2, same ten questions in two contexts: short 556 input tokens, 2628 output, 26.78 t/s; long 9796 input, 3177 output, 24.32 t/s. Semantic correctness 10/10 in each; strict scores 50/100 and 100/100 respectively (five numeric JSON values instead of strings in short response). R1 was truncated at 1200 output tokens, inconclusive. No matched unquantized quality baseline. These observations are transcribed from operator-provided console results; raw benchmark archives are not included here.

## Limitations and safeguards

- 128 MiB is an aggressive fit target, not guaranteed free VRAM. Keep Q8-256 or standard available as fallback.
- Server bound to loopback only. Observed warning: no API key and permissive CORS. Do not expose externally; authentication and origin restrictions must be evaluated before operational integration.
- No production configuration changes, no model binary publication, no approval for autonomous operation. NX-BENCH-004 qualification pending at time of documentation.
- Do not infer preserved intelligence across all tasks from the short quality probe. Compare matched workloads and validate long-context stability and strict structured output.
