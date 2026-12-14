# Gemma 4 E4B — G0-F16-512

2026-12-14 | Experimental candidate; not an operational approval. Learning OFF; Restricted; Free-only. Hardware RTX 3050 Laptop 6 GB, 24 GB RAM; llama.cpp CUDA b13170. Existing Ollama model `gemma4:e4b`.

```powershell
cd "$HOME\llama.cpp"
$line = ollama show gemma4:e4b --modelfile |
    Where-Object { $_ -match '^FROM\s+' } |
    Select-Object -First 1
$model = ($line -replace '^FROM\s+', '').Trim().Trim('"')
if (-not (Test-Path -LiteralPath $model -PathType Leaf)) { throw "Model file not found" }
.\llama-server.exe `
    -m "$model" `
    --alias gemma4:e4b `
    --ctx-size 16384 `
    --gpu-layers auto `
    --fit on `
    --fit-target 512 `
    --cache-type-k f16 `
    --cache-type-v f16 `
    --parallel 1 `
    --flash-attn on `
    --host 127.0.0.1 `
    --port 8080
```

Stop any other server using port 8080 before starting. Keep local-only; authorization and origin restrictions must be evaluated before operational deployment. Model blob identity not independently recorded in the supplied results. No weights archived.

NX-HW-003: one raw completion per profile, 20 input tokens, 1024 generated, same prompt, temperature 0.1, seed 42, no reused prompt tokens. G0 F16/512 = 39.59 t/s and 3690 MiB; G1 Q8/256 = 38.84 and 3572; G2 Q4/128 = 38.42 and 3498; G3 F16 forced 999 layers, fit off = 38.80 and 3690. GPU values are device-wide snapshots, not per-layer allocations. G0 preferred provisionally: fastest observed, retains F16 KV precision. Differences <3%, not statistically established. No evidence that forcing all layers or cache quantization improves short-prompt generation speed. Long-context quality not compared between these profiles. See `../runs/20261214/nx-hw-003/gemma-profiles.csv` and original ZIPs.
