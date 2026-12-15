# M153 — Practical OpenCode host readiness and recovery

**PARTIAL — offline host implementation and pilot verified; production deployment not authorized.**

Base 15e577e5f14b541ccda5096c8439ccce47ba67e5. Extends M151 and M149 without edits to shared Core, parser, bridge, directives, reporting, authority or recovery supervisor. The existing run_host -> run_task route remains the only engineering route. No service is installed, no actual provider calls or GitHub adapter pushes.

## One-time setup (on the operator's computer, only after Project Control authorization)

Reuse an already configured M151 JSON unchanged if valid; no migration is required. Otherwise, in the trusted native Linux/WSL deployment, from the deployed nexus directory:

```bash
python3 nexus_opencode_setup.py --help
python3 nexus_opencode_setup.py configure \
  --cli /absolute/path/to/approved/opencode \
  --cli-sha256 APPROVED_CLI_SHA256 \
  --policy /absolute/path/to/trusted-policy \
  --policy-sha256 APPROVED_POLICY_SHA256 \
  --observation /absolute/path/to/provider-observation.json \
  --model VERIFIED_CONFIGURED_MODEL \
  --authority-expires AUTHORIZED_EPOCH_SECONDS \
  --mirror /absolute/path/to/trusted-nazera.git
```

Replace uppercase placeholders with verified inputs. This is a one-time host setup, not a mission approval. Existing CLI on PATH can be used by omitting --cli (still pin its independently verified hash). The old NX_E8 binary can only be reused if its provenance, CLI compatibility and hash are independently established. The tool records the real local --version, creates private workspace/evidence directories, defaults to existing NEXUS user data layout (NEXUS_USER_DATA_DIR or ~/NEXUS), uses existing provider ledger layout, and refuses to overwrite an existing config. Use --data-root or --budget-db to reuse the actual existing ledger; do not silently create a second budget when an existing one is in use. Cross-Windows/WSL SQLite access must be validated before sharing a Windows-mounted ledger; otherwise move all authorized consumers to one verified host ledger under Project Control. Use --config before configure/check for a non-default configuration. Default Linux path: ~/.config/nexus/opencode-project.json.

The existing Linux-host GEMINI_API_KEY is reused; alternatively --gemini-key-file points to a mode-0600 host-owned file outside the mirror and workspace. Do not copy the value into the config, job, logs or chat. A Windows-only variable is not automatically visible to WSL: configure the existing credential once in the WSL host environment or use the existing protected file. No credential acquisition or prompt is implemented by this patch.

Reuse an independently trusted bare NAZERA mirror or specify --init-mirror to create an empty local bare repository (no fetch). To fetch an authorized exact ref later, supply --read-askpass pointing to an existing trusted executable, and include refresh_source:true and exact source_commit in the Coordinator mandate. M149 fixed remote broker fetches only https://github.com/IoanNatanael/nazera.git, verifies remote/ref/commit and rejects stale or non-FF movement. The policy must establish mirror provenance and read scope. An empty mirror is not ready until an authorized fetch. Never use the active checkout as mirror. LOCAL needs neither write credential nor publication lease. Optional GIT delivery uses --write-askpass only with external branch-scope/lease and explicit GIT mandate; --allow-create-branch is separate. No write permission is inferred from read access.

Windows PowerShell, once (example paths; set the actual trusted deployment path returned by configure):
```powershell
$env:NEXUS_OPENCODE_WSL_ENTRY = "/home/USER/trusted/nexus/nexus_opencode_host.py"
# Ubuntu is the default WSL distribution; set only if different.
# $env:NEXUS_OPENCODE_WSL_DISTRO = "YOUR_DISTRIBUTION"
# Optional if you used a non-default Linux configuration:
# $env:NEXUS_OPENCODE_PROJECT_CONFIG = "/home/USER/.config/nexus/custom.json"
```
Launch NEXUS from that environment, or persist the non-secret settings once at user level. No shell interpolation is used in WSL invocation. Actual WSL transport/descendant termination remain unqualified. Do not add a per-mission setup step.

## Readiness, without API calls

```bash
python3 nexus_opencode_setup.py check /absolute/path/to/validated-job.json
```

Job is the exact M151 dispatch object (mission_id, attempt_id, scope, prompt, deadline, model, mode). Preflight checks existing project authority, local CLI version/integrity and bubblewrap presence, trusted policy, provider observation, local quota and source-ref pin. It does NOT prove namespace operation, actual provider identity, file execution or current remote head. No provider request, Git refresh or publishing occurs. If refresh is explicitly required but local pin is absent, reports SOURCE_REFRESH_REQUIRED; if no standing read grant, SOURCE_REFRESH_NOT_AUTHORIZED. Expired authority/deadline is PROJECT_AUTHORITY_OR_DEADLINE_EXPIRED; stale observation READINESS_UNKNOWN; missing config PROJECT_HOST_CONFIG_MISSING. STOP/PAUSE denies new execution. There is no routine operator prompt.

## Exact host recovery handoff to M152 (no shared Core edits here)

```python
from nexus_opencode_host import recover_host
result = recover_host(original_job, cancel)
```

Pass the exact durable JSON from engineering_job:<attempt_id>, not a freshly constructed job (including original deadline). The host reads only existing evidence, native or WSL --recover; no CLI, policy process, Git, quota reservation, credential read or provider call. The original execution deadline/authority/observation can be expired; external STOP/PAUSE prevents execution, not historical observation. Caller cancellation still terminates the lookup. Preserve current mission/attempt and retired/STOP fences in M152 before any state transition. A successful historical outcome is not Coordinator acceptance. Never dispatch based on recovery.

New attempt journal final.json has a separate durable final.seal.json containing SHA-256 of exact identity and final bytes. This is an integrity checksum under the existing trusted host filesystem, not a cryptographic signature against a compromised host. Recovery verifies owner/permissions, exact mission/attempt/request hash and source/destination identity, final seal and event count/size/hash, then returns the existing Result with fallback_safe=False and evidence.recovery=VERIFIED or PARTIAL (unknown effects). It reports precise retained journal/workspace paths and whether the workspace still exists. M149 request hashes already bind call cap; recovery can match the original cap even after settings change. Existing duplicate run_host path uses this same read-only lookup before execution readiness. No new journal database.

Missing, incomplete, unsealed legacy or corrupted evidence returns UNCERTAIN/UNKNOWN with an actionable RECOVERY_* reason; do not re-seal old evidence automatically or relaunch. Legacy journal results already stored in the core can still be reconciled via the existing store mechanism. If workspace has changed or disappeared, verified historical evidence is not evidence of its current contents; inspect separately. M152 must connect this API to existing restart supervisor; this branch cannot modify that supervisor.

## Reproducible offline qualification (one command, separate test processes)

From nexus on an already provisioned Linux/WSL Python+Git environment:
```bash
python3 -m unittest -v test_m153_pilot test_m153_host test_m151_host && python3 -m unittest -v test_m149_engineering test_m149_runtime test_m147_project_adapter test_m147_provider_workspace test_m147_namespace
```
The suites use disposable local bare Git repos, actual subprocess test execution and local SQLite quota, simulated model/namespace/HTTP. See evidence for actual separate runs and the combined-process hang. No real inference, installation or checkout modification.

## Prepared real pilot — NOT authorized to execute in M153

Exact source branch candidate/f12-rc3-m151-executor-integration at 847b55b554bba44ed23d1b6959246482c65d1943 (readback verified); file nexus/qualification/nx_e2/input/sample.py blob 1ad07a75bbabad4c9ce8e4cdb143180541ea3cd2. It is an existing synthetic fixture with total(values) returning sum(values)+1. No production code change is needed. If the branch moves, do not silently substitute another commit: ask Project Control for a new pin.

After independent host qualification and explicit live pilot GO, Coordinator emits a fresh unique mission ID (not M153), agent CODEX_1 during verified cooldown, scope LOCAL_AND_GIT and the following prompt. Do not invoke the host directly to bypass ledger/STOP.

```text
NEXUS_ENGINEERING: {"source_ref":"candidate/f12-rc3-m151-executor-integration","source_commit":"847b55b554bba44ed23d1b6959246482c65d1943","source_path":"nexus/qualification/nx_e2/input/sample.py","source_blob":"1ad07a75bbabad4c9ce8e4cdb143180541ea3cd2","delivery":"LOCAL","tests":[["python3","-B","-c","import runpy; total=runpy.run_path('nexus/qualification/nx_e2/input/sample.py')['total']; assert total([])==0; assert total([1,2,3])==6; assert total([-5,2])==-3"]]}
Correct only the synthetic sample's total() function. Inspect source and diff, run the prescribed test, retain local result and report actual evidence. No commit, push, install or production changes.
```
Add refresh_source:true only if an authorized mirror refresh is needed. Expected baseline exit 1, final exit 0, actual CLI exit 0, one changed file, exact source/blob receipt, diff SHA-256, retained workspace, no commit/push and verified journal. Test_m153_pilot exercises the same exact file/blob and test logic in a disposable local repository with a deterministic substituted edit. The live pilot additionally needs actual CLI/tool execution evidence, provider calls/usage, namespace isolation and no secrets. Then issue a distinct independent mission (e.g., diagnostic of the original sample using a fresh ID and read-only LOCAL work; prescribed test confirms original behavior, no changes) while Codex remains cooled. Require actual route and both reports; no duplicated Codex launch, no repeat approval and no automatic publication. M152 owns real router cooldown test.

## Remaining operational dependencies (specific)

- The repo's aml/provider_readiness.py and nexus_provider_readiness.py explicitly evaluate static fixtures/presence and do not verify billing, provider model or runtime. config/aml/authority.v1.json is NLIB_SYNTHETIC with allow_real_tools=false, not a substitute for project export policy. Do not use either as live proof.
- Supply a real host-owned digest-pinned policy executable implementing the M151 actions (project/text/clone/data/refresh/publish/candidate), with standing project/history clearance and outbound payload protection. It must not be a permissive callback, model-generated permission or per-file human prompt. The offline fixture policy is deliberately synthetic and never production-ready.
- Supply an independently maintained expiring provider_observation.json for the same actual credential/project/model, attesting free-only billing, auth, model availability, reachability, quota remaining/reserve and cooldown. M151 consumes it; local SQLite counters cannot establish provider billing or remaining actual quota. No such authoritative service has been verified in this repository. Establish once from a trusted provider-account observation mechanism; no inference calls during M153, no invented readiness. Key presence alone is insufficient.
- Confirm actual installed WSL/OpenCode binary and bwrap isolation/child cleanup; validate shared ledger placement, scoped read authentication and exact-ref NAZERA fetch. Optional write needs real branch scope/lease. Actual operator machine and production credentials are not accessible in this environment.
- M152 must integrate read-only lookup and run full router/report/continuity qualification. Combined same-process suite timed out at a runtime fixture despite separate successful runs; cause not established, do not claim a clean full regression.

No merge/release/CI dispatch/installation/live Gemini/real adapter push/activation.
