# NEXUS — F12 RC2 local patch

Baseline: exact user archive nexus-v0.1(20261214-233643).zip. This is a local overlay, not a release or a replacement for the application directory. Close NEXUS only once the current mission and outstanding deliveries have been reconciled. Back up the full installation; extract the patch contents into nexus-v0.1 and accept replacements. Start initially with Autopilot off. No database, logs, configuration files, keys, model weights, scripts or executable launchers are included.

## Changes
- Idle configured Nemotron with unconfirmed gateway is not shown as active/relevant by default; inspect using Toți. Gateway presence is distinct from authorization or actual runtime confirmation. Real mission and authorization warning rows remain visible.
- Executor attribution follows recorded actual_executor (when present); OpenCode appears when its existing assignment is recorded. No new provider probe, runtime activation, fallback or mission dispatch.
- No-new-mandate receipts have explicit read-only clarification status; the Clarifică starea quick action prepares a draft and uses the existing context-bound operator confirmation. No automatic external query added, no STOP override, no forced retry. Technical status remains visible.
- Restore existing compact Codex quota panel in Operational Center (removed from the latest local source), without changing quota collection or settings.
- Settings clarify the actual local runtime fallback: Ornith via Ollama; Gemma is a separate AML candidate, not established here as automatic coordinator fallback.

## Verification
75 selected tests discovered: 72 passed, 3 skipped (optional PySide6 smoke tests), 0 failed. Nine source/test files parsed successfully. Tests were local synthetic/read-only checks; real Windows UI, live provider/fallback, actual coordinator receipt, and independent security acceptance remain open. No new autonomous behavior or provider requests were introduced. Existing execution, authorization and quota modules preserved. No GitHub publication or main merge in this local patch; local archive contains changes absent from the previous repository candidate. F12 remains open.
