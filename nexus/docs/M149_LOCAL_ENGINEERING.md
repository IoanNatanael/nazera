# M149 — Local engineering contract v2 (PARTIAL)

Extends M147; no change to the shared orchestrator, route UI, ledger or Worker I.
The production-facing entrypoint is nexus_opencode_runtime.run_task(req, config, cancel).
The old execute(req, auth, cancel) remains the underlying transport and a legacy
qualification entrypoint, not an alternative autonomous route.

## Contract

Request extends the M147 record with source_ref (branch name), source_commit (exact
40-hex SHA), optional source_path/source_blob (exact file and optional Git blob pin),
delivery LOCAL or GIT, and tests (tuple of argv tuples). The trusted coordinator
must derive worktree = workspace_root / Attempt(evidence_root, mission_id,
attempt_id).key and supply validated mission/attempt, prompt, deadline and call
budget. Source ref is independent of work_branch; even main may be read from a
trusted local NAZERA mirror without modifying it. Exact source branch and SHA,
checkout file content/Git blob/SHA-256 and full dependency context are verified.
Source branch and ordinary Git paths support Unicode and dotfiles; traversal,
Git metadata, unsafe Windows path forms and submodules remain excluded. No dependency
installation/network downloads inside sandbox; missing dependencies are actual
test failures. Pre-provision approved tools/dependencies externally.

HostConfig is built outside the mutable worker: mirror, workspace/evidence roots,
budget DB, configured CLI hash/version/model, deadline/call cap, standing
authorized(), provider_state(), data_clearance(), data_allowed(), credential(),
optional branch-scoped publish(), exact work_branch and permitted source refs
(default all authorized/cleared project branches). No per-file or command approval.
ProviderState is an expiring external observation of free-only, authentication,
model availability, reachability, quota remaining/reserve and cooldown. Local quota
snapshot and existing transactional agent_call guard reused; provider availability
cannot be inferred from local counters. Known provider/cooldown/quota no-effect
failure can be fallback-safe; unknown billing or authority is not. Actual router
must preserve explicit executor restrictions and skip cooled Codex; not wired here.

prepare_clone reads a pinned branch from the trusted mirror, creates a new local
candidate branch, verifies checkout content and removes origin. No active checkout
edits. nexus_opencode_mirror.refresh_mirror is a host-only fixed-NAZERA HTTPS
read/fetch broker for a later explicitly authorized network refresh. It requires a
trusted bare mirror, scoped read-only askpass and external authorization; exact
remote SHA is checked before and after fetch; non-FF/stale ref is rejected. This
refresh is not invoked by run_task, and must be wired by the trusted host before
provisioning. Interrupted staging refs require external reconciliation. No network
refresh executed in M149.

LOCAL: CLI can edit/test with no commit or push, even no-change diagnostics.
GIT: only on explicit delivery, successful final test/CLI and nonempty delta;
local commit if necessary, bundle and existing scoped host publisher. New remote
candidate ref only if trusted broker config allows creation. Existing remote ref
must equal pinned base. External branch lease, scope, candidate data clearance
and credential policy are required for actual GitHub broker. No force or protected
ref writes. No-change GIT returns NO_CHANGES_TO_PUBLISH without push.

## Evidence and effects

Worker observes baseline/final test subprocess argv, actual exit, duration, output
prefix, truncation, size and SHA-256; streams bounded CLI output and exit/hash.
Temporary Git index captures actual diff including ordinary untracked files without
requiring commit. Evidence journal persists sanitized policy-approved records and
final result outside worker mount, with stable attempt key and event hash. Retains
workspace for partial recovery; cancelled/unknown effects never replay. Duplicate
attempt directory creation is fenced even across restart: missing final result
means UNCERTAIN, recorded result must be reconciled, not re-executed. Integration
must retain evidence roots, reconcile incomplete attempts, and not reuse retired
IDs. The journal is per-attempt evidence, not a second shared authority ledger.

Observed commands are real subprocess exits, not model assertions, but in the
same sandbox and not independently adversarially qualified. Model can change the
tests; independent qualification is a separate gate. Output capped and sanitized,
external policy must reject secret/private data; truncated or withheld evidence is
explicit. In-flight Git/HTTP cancellation and descendant cleanup still require
qualification. A local SUCCESS is execution evidence, not proof task acceptance.
FAILED with final test nonzero is a retained partial result; no fallback.

## Verification

Run from nexus:
    python -m unittest -v test_m149_engineering test_m149_runtime test_m147_project_adapter test_m147_provider_workspace test_m147_namespace

M149 nine focused tests exercise two source refs, file/blob pin and branch
separation, stale/missing ref and unsafe path, protected destination, restart
fence and known-key redaction, actual local baseline/final subprocesses (pass,
fail and no-change) with the real host adapter protocol and worker evidence
helpers, optional local bare-remote branch creation/readback and stale target
rejection, three separate preflight cooldown cases, composed host runtime and
real SQLite quota across independent jobs, duplicate/identity conflict/restart,
and real local bare-mirror fetch including Unicode/dotfile retrieval. Namespace launcher and
provider response are deliberately substituted in protocol fixtures. Real Gemini,
actual OpenCode/WSL/bubblewrap, production external readiness and credential
services, dependency provisioning, in-flight Git cancellation and full-project
regression qualification remain gates. See exact test evidence separately. No installation, real cloud call,
CI dispatch, release, merge or activation.
