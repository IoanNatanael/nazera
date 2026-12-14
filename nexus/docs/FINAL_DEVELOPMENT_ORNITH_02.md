# NEXUS — ORNITH-02: configurable manual Brain advice
2026-12-14 | Parent 4375c6530351870c58e6832aa478e557fda4a039

## Implementation
In Settings / Creier & Executanți / Configurare, the existing NEXUS and Coordinator section has a manual AML analysis selector: legacy configuration or experimental Ornith 9B via llama.cpp. The setting brain_manual_runtime participates in the existing protected-settings transaction and stale-edit checks. Unset means legacy; invalid selection fails closed. No existing settings are migrated. This increment intentionally applies only to explicit manual advice requests, not automatic advice, model-based intent interpretation, normal chat, or local Agent execution.

The actual backend request_brain_advice uses the ORNITH-01 tool-free controller route when selected, subject to existing AML enablement, busy gates and local fallback policy (including night restriction). Even if Ollama is primary, this qualification route conservatively requires the existing local fallback permission. The local result identifies llama.cpp and ornith:9b; operator text remains local. An error is reported without automatic fallback. Recommendations are displayed/logged but bypass apply_local_action on this experimental path. This does not change approvals, mission state, dispatch, or real delivery. Automatic and legacy advice remain unchanged.

## Tests executed
Local snapshot /tmp/nexus-f05 reconstructed through ORNITH-01. Verified original backend.py e856983b9042d027f30dfbcb1280a7553ebabe46 and settings_page.py c8b52783510dd9da5a9d2fc817808d81de25e6c1; ORNITH-01 adapter, controller and test blobs matched the published hashes.
Command: python -m unittest test_ornith_manual_route test_llama_brain test_brain_operational test_cco_continuity test_cco_evidence -v.
Actual result: 57/57 methods PASS, 1.070 s. Six new tests exercise the real backend method extracted via AST with synthetic dependencies, including explicit selection, legacy and automatic behavior, disallowed settings, failures without fallback, and protected setting changes. No real inference calls. Settings source parsed and existing protected edit planner tested; no actual Qt widget or Windows UI run (PySide6 unavailable in local environment).
Tested blobs: backend.py 02ca21df760d8f6cea276628c789295509df1ee7; settings_page.py efe7340d23e27744d98c5396f50d8e4b568aa4e6; test_ornith_manual_route.py 9cde1e23001ca287e67974678997dbb26435e212.

## Qualification limits
Not production activation, not an agent executor, not a live server or GPU verification. The existing default is retained. The next qualification must verify the live b13170 server response and model alias, actual UI and local policy behavior before changing defaults. F08 AML qualification and F05 recovery remain open. No merge, deployment, external inference or actual operator configuration changes. Learning OFF; Restricted; Free-only.
