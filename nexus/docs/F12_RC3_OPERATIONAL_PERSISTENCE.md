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


## Phase 3 — Explicit Codex fallback order (operator incident M-131)

Operator requested Codex → OpenCode → Ornith, with a precise OpenCode failure reason before the local fallback. Screenshot shows Ornith processing M-131 and an eventual BLOCKED state; it does not establish the original mandate or which policy/configuration caused the route.

Static diagnosis: previous explicit Codex missions could be sent directly to Ollama by the secondary/disabled Codex branches. The quota fallback also gated OpenCode by Ornith eligibility and returned only a generic no-answer diagnostic. The OpenCode text authorization and engineering isolation contracts already exist.

Candidate changes:
- Explicit CODEX agents honor their assignment even when Codex is configured secondary. An unavailable/disabled explicit Codex enters the ordered fallback path. The quota cooldown is honored; known missing CLI is a pre-launch failure. Unclassified execution errors do not automatically replay.
- OpenCode text fallback is considered independently before Ornith eligibility. The existing external-transfer/free-project consent, pinned binary, isolated WSL sandbox, three-call cap and provider budget checks remain. No automatic transfer of local files, artifacts, workspace or secret-bearing text; engineering tasks still need their separate authorized file snapshot and budget.
- Distinguish missing authorization/key/binary/WSL, oversized/sensitive prompt, local-resource requirements, transport/HTTP/budget/sandbox failure and unusable results. Record the reason in events, mission conversation, status and subsequent reallocation evidence before starting Ornith. Do not log keys or raw transport errors.
- If Ornith is also forbidden or ineligible, mark BLOCKED with the route and reasons and retain the Coordinator quota notification. Explicitly delegated executors remain bound by the existing delegation policy. Missions explicitly assigned to OLLAMA_LOCAL are not redirected.
- Add test_f12_rc3_fallback_order.py with stubbed providers and policy checks.

Limitations: the OpenCode engineering path is not a general automatic substitute for Codex on arbitrary local repository work; this candidate does not expand file-transfer authority. The installed local settings, M-131 original mandate, API key, quotas, WSL and pinned CLI have not been inspected or verified on the operator's computer. Regression tests NOT_RUN. No merge or deployment. 


## Phase 4 — Configuration UI and Operational Center cleanup

Operator requested one fixed numbered execution route, without the legacy principal-executor presets (Codex, Ollama with Codex secondary, Ollama only, keep existing). Configuration now presents Codex CLI → OpenCode / Gemini → Ornith 9B in a single flat section, followed by separate NEXUS/Coordinator dialogue controls. The old visible and hidden preset combo widgets and their handlers were removed from this page. OpenCode free-project / text transfer authorization remains an explicit unchecked-by-default consent; Ornith fallback and time restriction are independent checkboxes. Existing reserve settings are retained unless explicitly edited. On explicit Save, legacy primary-provider / Codex-mode pairs are normalized to codex/primary using the existing protected settings conflict check; opening the page does not write settings. No changes to explicit mission authority or engineering file transfer approval.

Operational Center: remove its duplicate Codex quota panel and one-second UI refresh timer. Quota bars/countdowns remain in Settings → Codex; provider quota monitoring itself is unaffected. Existing mission filters, incident triage and KPI counts remain. This is the interpretation of the request to remove bars; the attached follow-up image available to the assistant was the earlier Coordinator screenshot, so the exact intended bars could not be visually confirmed.

Updated existing static UI regression contracts for fixed numbered route and quota panel placement; tests NOT_RUN and no rendered Qt screenshot or local installation verification. No merge or deployment.


## Post-install incident M-133 — rejected delegated mandate

Runtime evidence supplied by operator: Autopilot active, 8/8 browser tabs connected, M-133 rejected with “nu are nicio opțiune validă, disponibilă și autorizată pentru domeniul cerut”; generic JSON clarification sent once, then zero work. Issue #80 explicitly authorizes CODEX_1/CODEX_2 for offline qualification; Gemini would require a separately qualified agentic route, and automatic Ornith/Nemotron substitution is prohibited. The precise local cause of Codex unavailability is not established by the screenshot.

Static diagnosis: a rejected NEXUS delegation returned an empty UNCERTAIN group, which erased the mission identity from the normal registry. The previous generic clarification path limits consecutive synchronizations to one. The continuity supervisor did not classify an uncertain decision with no registered mission as actionable.

Hotfix: preserve rejected delegation evidence in SQLite, independent of subsequent receipts; distinguish BLOCKED_EXECUTOR from malformed JSON, report requested/observed eligible executors and known Codex policy or cooldown; migrate the exact legacy rejection receipt; consult for eligible independent work without silently retrying or expanding executor authority. Generic UNCERTAIN decisions with no active mission also receive bounded follow-up (60s changed evidence, 300s unchanged). STOP/auto-sync policy remains authoritative. No mission is fabricated or executed from the incident record. Explicit replacement lineage/registration resolves the corresponding missing blocked ID; full general disposition handling remains incomplete.

Regression fixture: test_f12_rc3_m133.py. No full runtime verification or deployment; tests authored, NOT_RUN at publication. The hotfix addresses the communication dead end, not the actual availability of Codex or the missing qualified Gemini engineering route.


## Post-install OpenCode quota and executor policy

Operator observed a direct NEXUS availability report with OpenCode UNKNOWN despite locally configured RPD values. Root cause: availability_report used a literal placeholder for OpenCode and did not read the actual provider limits or reservation ledger.

- Read the same provider_limits.json and provider_probe_budget.sqlite3 used by OpenCode routing, without rewriting either. Show configured RPD/RPM/TPM, daily reserved attempts and remaining local headroom, rolling 60s attempts and token estimates, provider daily-limit observations, and Pacific midnight reset. Missing ledger is UNKNOWN, not proof of full quota. Google project-wide quota and use elsewhere remain unverified; no API call or key value is sent.
- Report local text fallback consent, key presence, pinned CLI file presence and WSL detection, without executing any of these. These are prerequisites, not proof of availability or engineering qualification.
- Independent Nemotron and OLLAMA_LOCAL are retired from advertised executor selection and new direct dispatches; legacy mandates receive BLOCKED with an explicit reason. Ornith remains the internal last resort and may use the existing Ollama runtime. Historical identities, artifacts and settings are retained. The generic Codex → OpenCode → Ornith path and explicit delegated authority limits are unchanged; OpenCode engineering remains subject to its own authorized contract, not automatically added to delegated executor lists.
- Added quota snapshot and report tests, updated direct-report tests. Legacy tests that expect direct Nemotron or Ollama mission execution need review against the new operator policy. Tests NOT_RUN. No deployment or modification of the user's saved quota file.


## RC3 cleanup — one mission route, one report (operator decision)

Replace, do not layer over, the old active execution policies. Ordinary local mandates addressed to CODEX_1/CODEX_2 follow the hard-coded order Codex CLI → OpenCode → Ornith 9B. Old primary/secondary/disabled presets do not select a mission executor. The old direct Ollama and Nemotron branches and standalone quota notification generator were removed from the Autopilot execution path. Historical identities remain readable; new retired-executor mandates are blocked with an explicit reason. Manual chat/legacy compatibility APIs outside this Autopilot route are not removed wholesale. Explicit restricted delegation allowlists, operator STOP, free-only, authorized data scope, and the existing enable/time restrictions for the reserves remain authoritative.

Known Codex cooldown, missing CLI, and recognized pre-execution quota/login/service availability failures proceed to OpenCode. A partial result, tool event or uncertain executor effect is reported rather than silently replayed. A thread ID alone is not proof of executed work. OpenCode text mode and engineering mode share existing runtime/budget checks. Engineering reuses the existing exact, locally authorized file snapshot executor; the same local authorization can be recorded for the first Codex fallback. No new approval is manufactured from Coordinator text, no private workspace is transferred merely because Codex was unavailable, and a missing/invalid snapshot is recorded as ineligible. A claimed engineering attempt owns its outcome; ambiguous work is not automatically repeated. If OpenCode is ineligible or its text fallback fails, record the reason before considering Ornith. If none are eligible, send the mission's BLOCKED result.

Reports: reuse the already-published compact quota appendix on the same mission report. Remove the separate Codex quota-change notification mechanism and defer obsolete unsent quota-only notices (never retract an already initiated delivery). Mission evidence is formatted deterministically, without an extra inference summary. Quota reporting reads existing saved OpenCode caps and ledger; provider-wide quota remains UNKNOWN. Reconciliation and incident communications remain separate. Only a genuine current idle status request may receive a standalone quota response; narrative reason/next_mission text is not another request. Old settings and local evidence are preserved; the redundant secondary-provider selector is no longer consulted or edited by the fixed-route settings page.

Verification: actual isolated Python harness executed 17/17 assertions on four source excerpts copied from pinned commit c7a29ff57c30584a0fdd767f3e41375a9139140f, verified by matching normalized UTF-8 CRC32: _codex_execution_started e3cf7737, _queue_report d6f71280, _quota_update + limits_due 190314be, _try_codex_fallback d0f284a1. Tests used a synthetic SQLite settings table and stubbed providers, not the full application. Passed: initial quota rejection vs tool effects; no quota-only queued report on exhaustion/recovery; one atomic quota appendix; no overwrite of pending report; separate reconciliation; telemetry failure isolation; OpenCode success; failure before Ornith; consent refusal; authorized engineering dispatch selection; missing snapshot refusal; final-reserve block; restricted delegation; STOP. Existing regression tests were updated to the new contract, but the complete suite and Windows Qt startup/live provider execution are NOT_RUN. The later edits to error classification, report formatting and request recognition are static-only unless separately validated. Explicit M-140 engineering approval still needs the existing local authorization workflow; the ordinary GUI Approve button has not been redesigned here. Do not call this a release or claim live OpenCode programming qualification.
