# NEXUS Browser Bridge 0.9.22.1 — Continuity Safety Patch

Source: uploaded nexus-v0.1(20261213-190949).zip. This is a targeted replacement patch, not a whole installation.

## Behavior
- Automatic conversation rotation is suspended. An explicit limit notice can still be reported using the existing backend. A generic new-chat action no longer implies a limit. Poll handling checks Autopilot before reporting a limit.
- Project landing pages and legacy pending rotation records remain manual-only. Pending records are retained even after expiry; no automatic draft send, navigation or remapping. The original conversation association remains unchanged by the patched extension.
- Failed ordinary sends retain the draft and intent fence, and log guard flags/normalized lengths, not message content. The generic fallback that could click an unrelated control is removed. No safety guards are relaxed.
- Root cause of the historical stuck draft is NOT confirmed. This patch does not implement automatic rotation or confirm live browser behavior. Backend API, persistent artifact delivery, models and permissions are unchanged.

## Review and installation
1. Keep Autopilot stopped. Preserve the existing draft and conversation mappings; do not send a stale draft.
2. Compare SHA-256 of the current target files with PATCH_MANIFEST.json. If any mismatch, stop and review the diff; do not overwrite newer edits. Back up files to a separate location.
3. Copy only the four listed source/test files to their matching relative paths, retaining other project files. Do not copy diagnostic metadata to the extension folder.
4. From the project root run `node --check browser_bridge/content.js` and `node --test test*.cjs` (PowerShell can use `node --test (Get-ChildItem test*.cjs | ForEach-Object Name)`).
5. In Brave extensions reload the unpacked NEXUS extension, then refresh all its ChatGPT tabs only after preserving drafts and ensuring no active mission. Check bridge version 0.9.22.1. For the abandoned project tab, preserve the draft then close the tab after operator review; reopen the correct original conversation separately. Do not reuse the stale tab for other agents. Manual association is done through existing Echipa AI configuration after verifying the conversation identity. No manual database edits.
6. Codex review: inspect diff and hashes, run local tests, check Autopilot OFF, generic new-chat CTA, project landing, legacy pending hold, no remap/no send, and no prompt contents in diagnostics. Do not initiate chat rotation or external AI calls during review.

## Verification
Node v22.16.0: 58/58 synthetic browser tests passed (50 existing including a fixture location update; 8 new). JavaScript syntax check passed. Windows/Brave live validation and backend regression suite NOT RUN. No remote or local-PC changes made.
