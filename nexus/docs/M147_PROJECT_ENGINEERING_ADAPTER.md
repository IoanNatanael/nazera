# M147 — Project engineering adapter v1.0 (PARTIAL)

Candidate API: nexus_opencode_project.execute(Request, Authority, cancel) -> Result.
No orchestration, UI or authority ledger changed. Legacy qualification semantics
are retained; agent_call and the no-redirect guard have been shared, not duplicated.
No activation.
The new path directly mounts a dedicated full project clone inside Linux bubblewrap,
launches the configured and digest-pinned OpenCode CLI, uses a private loopback
relay, and returns a candidate Git bundle to a host-side scoped publisher.
It does not use the old selected-file snapshots, write-list, shell command allowlist,
per-mission consent or text-only transport. Existing paths remain for compatibility;
replacement of active callers is deferred to integration as mandated.

## Trust boundary and contract

Request: mission_id, attempt_id, repo, worktree, branch, prompt, deadline (epoch),
calls. Authority is constructed by trusted runtime outside the project: exact clone,
branch/base, CLI path/hash/version, actual configured model, max_calls, expiry,
ready(), relay(body, deadline), publish(bundle, branch, base, deadline, cancel).
Do not construct Authority from mission/model output or project configuration.
ready() must independently verify standing project authorization, current STOP/PAUSE,
provider authentication/connectivity, free-only billing and actual model availability,
data clearance, and expiry. Unknown = false. It must remain bounded/nonblocking.
The provisioner must create a dedicated clone with the exact branch/base, no shared
Git objects/alternates, no external mounts, secrets, secret-bearing history or
unapproved private material. A normal existing checkout is NOT safe merely because
it passes superficial checks. The model sees the entire cleared project including
NEXUS. nexus_opencode_workspace.prepare_clone provisions a fresh full clone from a trusted
local mirror, exact branch/base, no shared Git object store, no local dirty files,
no remote credential config, and standing data-clearance callback. The external
mirror provenance, data/history clearance and mount policy remain integration gates.

relay must independently check current authorization and free-tier proof, exact
Gemini endpoint/model and body/data policy, reserve each request transactionally
using existing provider budget, and return status/body (base64 SSE). It must never
return credentials, raw diagnostic logs or allow direct network from sandbox.
nexus_opencode_gemini_relay.gemini_relay implements the host-side fixed endpoint,
local transactional agent_call reservation, data-policy check and bounded transport.
The external readiness/data-clearance/credential services are mandatory integration
blockers. The existing agent_call reservation was moved unchanged to aml/provider_budget.py
and re-exported by legacy nexus_opencode; the direct/no-redirect guard is shared. A caller must not substitute permissive callbacks. No live call.
publish must import the candidate bundle into a clean quarantine Git repo, check
base ancestry and exact branch, enforce no force/no protected refs, scope remote
credentials and independently verify remote SHA. It must honor deadline/cancel.
nexus_opencode_local_publish.local_publisher uses a disposable local bare remote.
github_publisher uses only the fixed NAZERA HTTPS remote and a trusted external
askpass executable; it requires independent server-side credential/branch scope and
an exclusive branch lease (the pre-push base read is not atomic with the push).
No production credential scope or live remote operation asserted.

Result: version, status (SUCCESS/FAILED/BLOCKED/UNCERTAIN/CANCELLED),
effect (NONE/CONFIRMED/UNKNOWN), fallback_safe, reason_code, model, cli_version,
calls (relay attempts, not Google usage), commit, provider, evidence.
The publication callback returns Publication(commit, diff_sha256, changed_files),
from clean quarantine Git inspection and remote readback. The diff digest is
SHA-256 of Git raw diff metadata (not a patch or model text). Success means
remote commit independently read back, NOT that model code/tests are correct.
No post-launch automatic fallback; even cancelled/failed attempts may have effects.
No raw prompt, tool output, provider error or credential in result. No test claim
from CLI exit. Independent test metadata and durable attempt dedup are deferred.
Only isolation unavailable after valid preflight is currently eligible for fallback.

Linux: candidate uses /usr/bin/bwrap, separate namespace, read-only selected OS directories/CLI/helper,
no network except loopback, disposable HOME, no host environment. Requires external
trusted provisioning and STOP supervisor. Windows: run adapter inside dedicated WSL
Linux with no host-drive mounts passed to worker; native Windows launch unsupported.
Exact CLI flags/config follow existing NX worker; must be qualified on pinned CLI.
Potential limitations: nested process cancellation and pipe/broker blocking need
adversarial testing; external STOP is essential. Sandbox output/bundle is untrusted;
fixture publisher is not proof of production branch enforcement. No live Gemini
requests, local installation, CI dispatch, or real remote fixture push authorized.

## Tests

Run from nexus:
    python -m unittest -v test_m147_project_adapter test_m147_provider_workspace test_m147_namespace

Tests authored for prelaunch cancellation, authority/CLI integrity, missing isolation,
full-clone provisioning from a local mirror, clearance denial, transactional provider
quota, credential/body exclusion, free-only gating, and cancellation before send,
and local bare Git bundle publication with branch rejection and stale-base rejection.
Not a real OpenCode engineering pilot. Fake CLI is used as integrity fixture; a separate fake subprocess exercises
host protocol, local edit, syntax test, commit and bare remote publication, postlaunch
uncertainty and cancellation. The subprocess fixture deliberately bypasses the
namespace launcher and cannot prove isolation. test_m147_namespace authors actual bubblewrap + synthetic executable tests for
outside-path/credential exclusion, edit/commit/publish and child cleanup; skipped
when bubblewrap is unavailable. Remaining validation: execute namespace tests,
provider revocation during live transport and process tree cancellation,
Windows/WSL, production broker, independent tests and remote conflict race.

The host watchdog independently signals the namespace on STOP/deadline even
while a relay callback is blocked. STOP/PAUSE must set the external cancel handle.
An in-flight HTTP or Git operation cannot be retracted; the broker checks STOP
before each Git command, with bounded command timeouts, but cancellation of an
already-running Git/credential helper needs further adversarial qualification.
Provider usage is local attempt evidence only; actual provider token/model-response
metadata and remote quota remain unknown until qualified. No activation authority.
