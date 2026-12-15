# M151 — Unified executor integration candidate (PARTIAL)

Scope: exact M148+M149 integration base 508b4264ccccd4651aa62960d90162bfc17e737d.
No main merge, release, install, live provider, CI dispatch or live adapter push.
No change to the M150 recovery/outbox implementation, parser, backend or UI.
The minimal admission hunk in OrchestratorStore.add_missions/approve/approve_all
changes only OPENCODE approval semantics; Project Control must reconcile that
hunk if M150 edited admission concurrently. No new authority ledger.

## Active route

AutopilotController._run_step and _try_codex_fallback call nexus_engineering.dispatch
for explicit OPENCODE and eligible Codex failure/cooldown. dispatch claims the
existing attempt via mark_dispatched, records exact job identity and typed
outcome in the existing store, and calls nexus_opencode_host.run_host -> the
M149 run_task for engineering. record_dispatch_result uses the existing normal
result/report pipeline, with sanitized bounded actual observation excerpts and
exact retained workspace/journal path and attempt key. Successful execution
is not acceptance. Historical snapshot helper dispatch_snapshot_fixture and
legacy text qualification APIs remain readable, but the normal local route
no longer invokes them. Old snapshot-specific tests have historical semantics;
do not infer they pass under changed operational requirements.

Known Codex cooldown skips mission launch and limit polling until expiry.
A Codex runner error without explicit execution_started=False cannot prove
no effect. Codex preflight is not required for a cooled OpenCode route.
No fallback after unknown effects. Explicit executor exclusions remain binding.
Ornith only receives compatible text tasks with existing local eligibility
and no-effect predecessor; it lacks exact pinned-source/branch isolation,
so a pinned engineering job blocked on OpenCode remains BLOCKED, not run against
an unrelated checkout. Text work with no tool need uses the same quota-guarded
Gemini relay without tools, marked TEXT_ONLY (no OpenCode CLI execution).
The existing opencode_text_fallback setting applies only to fallback text.
No per-file/operator snapshot consent for ordinary project engineering.

## Supported mandate format

One line in the already validated Coordinator mandate:
```
NEXUS_ENGINEERING: {"source_ref":"main","source_commit":"<40 hex>","source_path":"nexus/example.py","delivery":"LOCAL","tests":[["python3","-B","-m","unittest","discover"]]}
```
Optional source_blob, work_branch, refresh_source. Explicit GIT requires
authorized candidate work_branch; LOCAL defaults to candidate/nexus-local/<id>
and never publishes. Omitted source_commit pins the current trusted mirror
branch (not a claim of latest remote head); refresh_source=true requires exact
source_commit and standing host permission to refresh the fixed NAZERA remote.
Exact labels Source ref / Source branch / Ramura sursa, Source commit /
Commit sursa, Source path / Fisier sursa, Work branch / Ramura autorizata,
Delivery / Livrare, Tests argv (JSON), Refresh source (JSON boolean) also accepted.
Ambiguous/no source metadata returns COORDINATOR_SOURCE_CONTRACT_REQUIRED in
the normal report; missing dependencies are also reported to Coordinator.
No implicit Git publication, no arbitrary URL, no input artifact upload to Gemini.

## Trusted host bootstrap (not installed)

NEXUS_OPENCODE_PROJECT_CONFIG is a path to a host-owned JSON file outside
the worker/mirror/evidence roots. On Windows this is a Linux absolute path;
NEXUS_OPENCODE_WSL_DISTRO and NEXUS_OPENCODE_WSL_ENTRY select a trusted
WSL distribution and absolute deployed nexus_opencode_host.py entry.
Windows invokes wsl.exe --distribution ... --exec /usr/bin/python3 -B entry
--host config without shell interpolation. The existing M149 runtime then
runs native Linux bubblewrap and configured CLI; credential never enters
the model subprocess or job JSON. EOF on the parent pipe requests cancellation;
external STOP/PAUSE files remain independent. Unconfirmed WSL cleanup is UNKNOWN,
not a new attempt. WSL transport is implemented but not qualified on Windows.

Required host JSON fields: repo=IoanNatanael/nazera, standing_project_authority=true,
free_only=true, mirror (trusted bare mirror), workspace_root, evidence_root,
cli, cli_sha256, cli_version, policy_program, policy_sha256,
provider_observation, stop_file, pause_file, model, max_calls (1..40),
authority_expires (epoch), work_branch_prefixes (candidate/.../), source_refs
(default ["*"]). budget_db defaults to existing provider ledger path in host.
gemini_key_file (private mode) or existing GEMINI_API_KEY on the Linux host.
All configured paths and credentials must be external to the worker.
Optional allow_refresh/read_askpass, allow_git_delivery/write_askpass,
allow_create_branch. External server-side scope/lease and trusted read/write
askpass executables must be supplied, not inferred. No actual provider call
or production GitHub operation in this development stage.

The independently maintained provider_observation JSON includes repo, model,
free_only, authenticated, model_verified, reachable, remaining, reserve,
expires and optional cooldown_until. Never substitute local quota counts for
provider billing proof. The runtime shares the existing SQLite quota ledger.
The trusted policy executable (digest-pinned) exits zero only after checking
the applicable standing authority/clearance action: project REPO REF BRANCH
DELIVERY; text REPO; clone PATH BASE; data (payload on stdin); refresh REPO REF;
publish REPO BRANCH (server-side scope and exclusive lease); candidate PATH BASE
HEAD. It must not be a permissive production callback or an operator prompt
per file. Real policy and independent provider observation services are
deployment prerequisites and not invented by this candidate. This is a
bootstrap contract using actual M149 broker; no production readiness claimed.

STOP/PAUSE combines Autopilot step, existing stop/hold/retirement directives,
individual local controls, external STOP/PAUSE files and deadline. OpenCode
individual PAUSE is terminal safe cancellation, not suspend/resume; a stopped
attempt is retained for reconciliation. Default host job deadline is 3600s,
bounded by standing authorization and provider expiry.

## M150 handoff

reconcile_saved_attempt(ap,mission,cancel) reads the existing store's exact
engineering_job and engineering_result for the same attempt, verifies mandate
identity, and never invokes an executor. M149 host lookup also verifies exact
request hash and returns the saved journal final on duplicate exact dispatch.
M150 owns actual recovery state transitions. A crash before store-result
persistence needs M150 integration of read-only host journal lookup; absent
proof stays UNKNOWN, never auto-replayed. Do not edit M150 branch here.

## Test intent

test_m151_host: real local Git and M149 runtime composition, fake namespace/
CLI behavior, mock HTTP; native host policy/config fixture, pinned file, LOCAL
no commit/push, duplicate exact identity/conflict, Free-only/cooldown/PAUSE,
GIT protected/unauthorized, explicit text no tools. test_m151_executor_integration:
actual store/controller with fake host results, cooldown, explicit OPENCODE,
report, saved attempt, unknown, compatible text Ornith, pinned engineering
incompatibility, explicit exclusion, PAUSE and clarification. See separate
evidence for what actually executed. Real Windows/Gemini and production policy
services remain release gates.