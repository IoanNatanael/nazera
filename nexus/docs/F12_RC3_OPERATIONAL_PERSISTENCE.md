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


## Phase 2 — continuation (candidate; replaces phase 1's implementation limits where noted)

- Five read-only request categories: executor/quota, mission registry, report/receipt, conversation/rotation, and progress. Plain questions and recognized top-level JSON metadata are supported, including explicit `nexus_request: {"type":"report_status"}`. Worker prompts are never examined for operational requests. Requests persist independently of later receipts; different report delivery IDs distinguish identical questions. Answers summarize existing evidence, never launch a mission or probe.
- A non-final empty CONTINUE or STANDBY without an explicit blocker now triggers bounded consultation. The prior clean-STANDBY regression has been intentionally updated. Explicit operator-blocked and STOP behavior remains.
- Structured `supersedes` now survives parsing. Import stores predecessor/successor lineage in the same transaction. An identical prompt may be authorized under a new ID only when matching predecessors belong to the explicit chain and no predecessor is active, uncertain, operator-stopped, or a local chat. An already superseded missing ID is no longer treated as a fresh missing mandate; unconfirmed results remain independent. Delegated NEXUS executor groups retain the original stricter cross-executor duplicate gate.
- Exact-turn historical recovery: when the latest matching receipt explicitly references every missing ID, status authorizes continuation, the original report remains current and the exact historical turn is proven, the original mandate may be imported and auto-approved without an extra operator click. Ambiguous/stale historical mandates remain conserved and trigger replacement consultation. The independent backend supervisor rechecks conserved historical evidence each minute even during a local run.
- Deferred receipt reconciliation now covers FAILED, BLOCKED, CANCELLED and UNCERTAIN as well as RESULT_READY; acknowledging an uncertain report never changes uncertainty into success.
- Independent supervision can consult about unresolved incidents while a local step is running. Existing normal report and dialogue priority and the single Coordinator slot remain.

### Residual risks / unimplemented scope
- Full DOM recovery of partial captures and historical turns from rotated-out conversations remains unresolved. The existing browser minute scan is still constrained by mapped tab, observed busy state, and accessible DOM. No blind resend.
- No structured Coordinator disposition ledger for final rejection/abandonment of an UNCERTAIN mission is implemented yet; explicit replacements for uncertain old executions require separate reconciliation first. The same-ID retry policy is not changed. A complete replacement of an old uncertain attempt needs a safe terminal/fencing decision.
- Non-status operational requests outside these five recognized types still use existing generic dialogue. Historical direct questions and identical free-text requests without distinct delivery IDs are not fully covered. A direct request's original mapped conversation must remain current.
- No full validation of fairness under sustained report traffic or actual eight-hour run. The separate communication budgets are implementation choices, not a guarantee of progress.
- No local installation or deployment. All new and existing tests NOT_RUN at publication. The phase 2 code has only been inspected and verified by GitHub readback.

### Phase 2 tests
Run `test_f12_rc3_phase2.py`, `test_f12_rc3_continuity.py` and all existing receipt, authority, dialogue, recovery, rotation, and coordinator synchronization regression suites in an isolated checkout. No release acceptance without runtime evidence.
