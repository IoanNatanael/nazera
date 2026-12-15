# F12 RC3 — Operational Persistence & direct Coordinator requests (phase 1 candidate)

Base: F12 RC2, 27e3a161cc264659d69c32668dd864d3da889014.

## Operator requirements and incidents

- No individual result, failure, uncertainty or missing mandate should cause global passive standby.
- M-126 was reportedly issued, then stranded as a late reply while the Coordinator still referenced it.
- NEXUS should answer local executor availability requests addressed to itself without requiring a worker mission. The M-125/M-126 exchange explicitly requested availability using already observed information, not new probes.
- Preserve operator STOP, authority, restricted scope, free-only policy and evidence; no blind duplicate executions.

## Candidate implementation

1. A deterministic continuity supervisor runs before the existing passive standby branch. It identifies UNCERTAIN, held unconfirmed reports, terminal missions still indicated pending, missing mission IDs, and missing mandates in provenance-bound conserved replies. It requests explicit disposition or replacement with a new ID and supersedes, plus independent eligible work. Empty CONTINUE decisions prompt a check for unresolved work even when no local incident is known.
2. Consultation cooldown survives restart: changed incident set at least 60 seconds apart, unchanged at least 300 seconds. The queued report and cooldown marker commit together. Existing report receipt and original-turn proofs remain intact.
3. Direct executor availability questions (plain Romanian/English or recognized top-level JSON metadata, not worker prompt contents) enter a durable operational request record rather than a mission. A newer Coordinator receipt does not erase the request. The existing dialogue channel carries a deterministic answer based on local executable detection, existing Codex quota windows, cached service health, occupancy, and known policy. Unverified/stale states are labeled as such. No model calls, test launches, new providers, or execution authority are granted for this answer.
4. Direct status answers have a separate 60-second / 12-per-hour communication budget. Unconfirmed deferred read-only answers can be regenerated after cooldown. They do not automatically replay worker tasks.

## Remaining work and limits

- Existing browser minute scans remain unchanged; full automatic recovery of ambiguous historical replies, incomplete captures, old/rotated chats and reapproval handling is not implemented here.
- Explicit replacement lineage and controlled duplicate-prompt exceptions remain pending. A supersedes field is requested, but the original import contract still needs lineage-aware acceptance and disposition storage. An unresolved historical mandate may continue to generate consultation until that is implemented.
- The supervisor is wired into the main step's idle/report branch, not yet independently during all long local runs. Single shared Coordinator report slot and dialogue readiness can still delay both lanes.
- Direct request handling is implemented for executor availability; other general operational questions still use the existing dialogue mechanism. Deferred historical direct requests, old origin rotation and arbitrary request types need further qualification. No local execution or arbitrary command authority is added.
- No local installation changed, no merge/release/CI initiated intentionally. Tests are authored, NOT_RUN; no runtime claim. Eight-hour supervised soak and existing regression suites remain required.

## Acceptance checklist

Run test_f12_rc3_continuity.py; then existing test_dialogue.py, test_recovery_0911.py, test_report_reconciliation.py, test_coordinator_autosync_0923.py, stop and authority regression suites, and browser bridge suites in isolated checkout. Confirm no request becomes a mission or silently grants authority; simulate M-126 and repeated CONTINUE, restart, worker and Coordinator failures, stale telemetry, late replies and local executor quotas. Validate on operator's actual installation only after approval. F12 RC3 is not accepted.
