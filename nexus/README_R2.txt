NEXUS — Performance R2 + Report Controls
Base: nexus-v0.1(20261213-222917).zip (latest uploaded source, with Live Control Static UI patch).

Stop Autopilot and close NEXUS. Back up the files listed in PATCH_MANIFEST_R2.json.
Compare before_sha256 values to the local installation, then extract this patch into nexus-v0.1.
Do not extract into a parent directory. No databases, settings data or Browser Bridge files are included.
Restart with Autopilot off; check Diagnostic Live and report inventory before continuing.

Report controls: type “trimite aceste 4 rezultate catre coordonator”. Select a report.
- If previous delivery evidence exists, recovery-only checks the original delivery without retransmitting.
- If an original prepared report has no previous delivery evidence, the First delivery button requires explicit verification that it was not manually sent. This queues the original ID through the existing pipeline. Queueing is not confirmed delivery.
- If a late reply is conserved, inspect it via the existing inspector. Do not mark anything reported without the receipt protocol.
- The current coordinator, result version, report fingerprint and pending slot are rechecked. Reports retain their original grouping; no automatic batch retry or re-launch is included.
- The controls need an active Autopilot for Bridge work, and do not start it automatically. Normal Autopilot behavior is otherwise unchanged.

Performance: live data acquisition uses the backend registered worker, one request in flight. UI renders results via signal, ignores results for stale views/filters. No graph build outside Neural Flow. The stream collectors share a single mission list; agent bar reuses recent presentation data and retains chips unless membership changes. Hidden overview signal refreshes are suppressed. Codex discovery is cached for display only. Advisory evidence is obtained inside the advice worker.

Tests run: 57 pass, 1 skip (PySide6 unavailable), 0 fail. Actual Windows rendering, responsiveness and browser delivery are not qualified. The uploaded SQLite snapshot has no RESULT_READY rows or deferred_report records, so the four real reports cannot be reproduced from that archive. The patch cannot guarantee their automatic delivery; their current evidence must be inspected. Existing Autopilot supervisor and some UI work remain synchronous; no FPS measurement is claimed.
