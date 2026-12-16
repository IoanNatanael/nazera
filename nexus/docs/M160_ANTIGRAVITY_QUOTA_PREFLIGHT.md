# M160 — Antigravity quota preflight (dormant candidate)

## Scope and evidence

GO: Issue #107. Base 010259e01795b26e5777ca3e7139a4ed078f3c81, tree 9d1ebc43184a81b323057a5d148513948dd6da5c. Candidate code/test commit 712d427e19ab73bc862072272c940e0163c8f59e, tree 167f4c1b05feb5f652f55cb50665a40b39a84560. Independent of M159. Q2 accepted chain is unmodified. No activation.

Operator evidence in #107: Windows agy version 1.5.31; models listing includes Gemini 4 Neon/Carbon/Hydrogen, Orchestrator variants, Claude Opus/Sonnet 5.5; no configured MCP servers reported. Only the sanitized fields summarized in the mandate are available to this worker; no full byte-for-byte usage transcript or independently observed CLI session. Test FIXTURE is explicitly a minimal projection of those fields, with the two groups identified by their bucket ID pairs, and a synthetic fixed observation clock. Additional positive/invalid cases are in-memory mutations for defensive testing, not new real quota observations.

| Bucket | Remaining fraction | Disabled | Reset UTC (reported) |
|---|---:|---|---|
| gemini-weekly | 0 | not reported disabled | 2026-12-16T13:54:57Z |
| gemini-5h | 1 | true | absent |
| 3p-weekly | 0 | not reported disabled | 2026-12-16T22:34:25Z |
| 3p-5h | 1 | true | absent |

At the fixture observation both groups are EXHAUSTED; disabled five-hour buckets are not availability. The reset times are not promises of future availability. num_turns=0 and total_tokens=0 describe the reported usage, not the absence of paid-credit eligibility. Neither an AI Studio rate-limit row nor the model list establishes CLI authentication equivalence, billing safety or model-to-bucket entitlement.

## Minimal implementation

nexus_antigravity_quota.py: pure parse_usage(raw, observed_at), immutable Window/Observation, balances(observation, now), and explicit one-shot read_usage(exe, verified_version, timeout). No caller added. Uses only Python standard library. The reader uses the fixed argv [trusted absolute native agy path, usage, --json], no shell, prompt, model selection, retry or persistence. It refuses versions other than 1.5.31, relative path and non-native Windows scripts. verified_version is a caller precondition, not an independently measured version or integrity proof. Discards stderr, returns bounded reason codes rather than raw CLI output or credentials. At most 256 KiB+1 stdout bytes consumed, 15 s maximum observation timeout plus bounded direct-child cleanup, one transient reader thread per invocation. Direct child kill/reap is best effort; a descendant retaining the pipe or an OS-level launch/termination failure has not been qualified on Windows. Do not treat this as process-tree containment.

Strict known SUCCESS/usage envelope, exact two groups consisting of gemini-weekly/gemini-5h and 3p-weekly/3p-5h, unique JSON keys and bucket IDs, finite numeric fraction 0..1 (bool rejected), typed disabled flag (absent defaults false), enabled reset required, UTC ISO timestamp Z or +00:00. Unknown/missing/duplicate/mixed groups, malformed values, timeout, nonzero exit, oversized output and invalid path fail closed. Unrecognized group metadata is not used as authority: only bucket membership identifies a group. No partial positive result survives an invalid envelope. Metadata outside this projection is not interpreted; before operational use compare against a complete sanitized raw response.

balances rechecks freshness and reset at every read. Uses the existing Codex display freshness convention (660 seconds); any expired observation, future timestamp or expired enabled reset cannot produce a positive balance. A current enabled zero cap is EXHAUSTED; disabled short windows are ignored, disabled weekly is UNKNOWN. POSITIVE_BALANCE is a measurement only; billing always UNKNOWN. Never map this to an execution permission or fallback decision.

## Integration path — not activated

Reuse existing controller quota-refresh ownership in nexus_orchestrator.py: limits_due/_check_limits/_refresh_limits (existing single guard, monotonic due timestamp, observation generation check). Existing Codex implementation nexus_quota.read_limits is provider-specific; its _quota_update writes codex_limits_v1 and changes codex_blocked_until. Do NOT pass AGY observations to _quota_update or overwrite Codex windows/cooldown. Future authorized delta should extend the existing refresh owner with an independent provider observation and separate due/freshness values, use existing settings/cache infrastructure if persistence is necessary, and project through existing compact_quota_summary/availability_report. No new scheduler, supervisor, service, DB or periodic Coordinator message. A bounded interval proposed for future review: 300 s with earlier refresh only after a known reset; do not retry tightly on UNKNOWN/error, never infer reset replenishment, serialize probe via existing guard. Explicit opt-in and trusted native host path required. These are design proposals, not changes to RC3 or monitoring already running.

Before automatic use or routing:
1. Obtain actual sanitized full usage JSON and independently verify native executable/version/path/integrity and authenticated account context. Verify field projection, group mapping and disabled semantics on real Windows, under existing host trust boundary. No secrets in telemetry.
2. Prove FREE-only enforcement independently of quota observation: verified plan/billing restriction that cannot purchase/use paid credits, including exhausted and disabled windows. Until proven, execution is NO-GO even with POSITIVE_BALANCE. No fallback to paid account, AI Studio credentials or unqualified model.
3. Prove sandbox/host containment, restricted permissions, no unapproved MCP/tool/network/repository access; trusted caller only, no mission-supplied path, arguments or executable. Qualify descendant termination and cancellation, no automatic replay after ambiguous effects; no provider/model call for preflight tests.
4. Any future execution adapter must integrate exact mandate/attempt/result identity, durable effect/receipt evidence, STOP/PAUSE, existing policy and qualified fallback contract; no additional ledger. Separate approval and regression/security qualification before any routing/activation. M159 ledger issue is independent.

## Actual tests

Linux Python 3.13.5, standard library only. Two complete standalone source files authored and executed in /tmp/m160; no repository extracts needed. Command:
    
    python -B -m unittest -v test_m160_antigravity_quota

Observed 10/10 tests PASS, exit 0, 2.407 s. Seven pure parser/policy tests (including subtests), three real local fake-executable subprocess tests (fixed argv, success, nonzero despite valid JSON, bounded timeout and oversized stdout). No installed agy invocation, actual account or network/provider requests. No full RC3 rerun: mandate forbids modifying qualified chain and only new independent module tested. Windows native CLI/process-tree behavior NOT_RUN; full raw schema verification NOT_RUN; billing/sandbox/execution qualification NOT_RUN.

Exact tested Git blob SHA-1 (git hash-object matched GitHub create_blob return):
- nexus/nexus_antigravity_quota.py f6a9a7c53b2bcc9538053da8f8053dcd5e1f7982
- nexus/test_m160_antigravity_quota.py 8dcfb0fcbdea90e17ea8c0833268e6a932ff7e91

Operator offline test: from disposable checkout of candidate, cd nexus, run the command above using existing Python. POSIX fake executable tests explicitly skip on Windows; that skip is not a Windows qualification. No install or CI needed. Existing quality workflow only auto-triggers main/feature/**; no workflow/runner edits, no CI dispatch. No core, host ledger, UI, fallback, release or configuration changes. Candidate delivery only; activation NO-GO.
