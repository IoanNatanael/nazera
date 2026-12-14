NEXUS v0.12.0 — NX-E1 Provider Qualification Preview (cumulative CCO-08)

Install: close NEXUS, stop Autopilot, back up files. Compare baseline/CCO hashes in NX_E1_MANIFEST.json. Extract into the application root only if hashes match. No browser extension reload. Do not overwrite unrelated changes. This patch is local and private.

Settings > Creier & Executanți > Alternative: explicit local detection of OpenCode on PATH and presence of GEMINI_API_KEY (no secret displayed). The quota calculator is advisory, uses the operator-supplied remaining shared project calls, and leaves the current executor and settings unchanged. The default quota is unknown. A detected binary or key is not proof of working access.

CLI inventory (no network):
  py -3 nexus_provider_probe.py

Optional one-shot Gemini text qualification: first check AI Studio's actual project tier, billing disabled, and remaining quota; ensure authorization for one external synthetic request. Set GEMINI_API_KEY in the local process environment using your usual secure method; never paste credentials into chat or log files. The probe sends only a fixed toy Python sum question, no NAZERA/NEXUS content, workspace, tools or files. Example numbers ONLY, replace them with actual remaining calls and reserve:
  py -3 nexus_provider_probe.py --probe --model gemini-3.5-flash-lite --confirm-free-project --remaining 500 --reserve 100
  (Alternative allowed model: gemini-3.8-flash.)

TEXT_PROBE_PASS confirms only the fixed expected answer returned by the endpoint. It never qualifies OpenCode or a mission executor. The CLI trusts the operator's confirmation; cannot independently verify billing or quota. No fallback or automatic retry; 429, authentication failure, timeout and invalid output remain explicit outcomes. A new invocation would make another request; this is not a quota enforcement ledger. No live call was made in this build. OpenCode is detected, not installed or run. No automatic dispatch changes; Codex, Ollama and Nemotron remain as configured. No database or credentials included.

Tests from the application root:
  py -3 -m unittest -v test_provider_qualification
  py -3 -m unittest -q test_cco_continuity test_cco_evidence test_cco_review test_cco_outcomes test_cco_deferred_integrity test_cco_archive_reopen test_cco_local_inspection test_cco_local_recovery test_provider_qualification

Official references checked 2026-12-14:
 https://opencode.ai/docs/providers/
 https://opencode.ai/docs/permissions/
 https://ai.google.dev/gemini-api/docs/pricing/
 https://ai.google.dev/gemini-api/docs/rate-limits

Remaining: Windows/Qt check; actual provider authorization, privacy, quota and isolation verification; OpenCode qualification on synthetic workspace; no operational activation before acceptance. CCO-09 remains incomplete. The real four outstanding reports were not reconciled by this patch.
