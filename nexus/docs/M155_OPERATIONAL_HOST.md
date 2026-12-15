# M155 — Operational host: one-time setup and qualification

**Offline host candidate; ready for independent review and real-machine qualification, not authorization for live inference.** Base 300f32d3b6c122fb8f55c847a86dd6ad2c8688ab. No changes to M154 Core or recovery caller.

## What was simplified

The normal LOCAL path uses the supplied nexus_opencode_policy.py, not a separately invented policy executable. One host-owned, digest-pinned configuration records standing export consent for NAZERA and its authorized history. The existing clone, namespace, exact ref, attempt, STOP/PAUSE, quota and result journal are reused. The policy verifies exact clone HEAD/work branch and workspace boundary, scans accessible Git objects and credential-like historical filenames, rejects recognized credential signatures and the actual host Gemini key, and bounds the scan at 256 MB of object data. The existing outbound redaction and fixed-endpoint relay remain. Unknown, oversized or flagged history is denied before inference. No per-file or per-mission human approval.

This is not a DLP guarantee: arbitrary encodings, unknown credential forms or opaque binary data may evade signature checks. Before enabling export, the operator must establish that the authorized project/history is appropriate for the Gemini free-tier data terms; a real mirror history scan has not been run in this stage. No automatic exception to the scan, no outside-project or host credential mount. LOCAL denies GIT delivery and needs no write credential/lease. Optional GIT keeps the existing independently scoped external publisher and policy; do not grant publication by merely setting allow_git_delivery in LOCAL config.

The new ACCOUNT_METADATA_V1 mode eliminates the manually renewed provider_observation.json. It uses an already authenticated, approved gcloud identity (host only) and the existing Gemini key. After separate live authorization, it reads:
- API Keys lookupKey: verifies the key belongs to the configured project number, with a nonempty key resource name;
- Cloud Billing getBillingInfo: requires billingEnabled=false **and** an empty billingAccountName (unlinked, not merely inactive);
- Gemini models.get: verifies the exact configured model metadata and generateContent support.

The code does not perform any billing changes. Failed, missing, mismatched, unauthorized or linked billing metadata blocks inference. The provider observation is short-lived in memory; the full account checks are refreshed immediately before each inference send, after transactional local reservation. The credential is bound to the attempt; changes revoke the send. No automatic paid model/project/provider substitution. The existing ledger remains the hard local cap (configured RPD/RPM/TPM and per-mission attempts). The local cap is NOT the actual provider's remaining quota; result evidence says LOCAL_CAP_ONLY, MODEL_METADATA_ONLY, remote_remaining_verified=false. A model metadata read does not prove generation availability. Actual availability is observed only when a later, separately authorized inference returns; errors are preserved. 429 responses persist a cooldown in the same SQLite DB (daily limits retain existing daily-exhausted record); other 429 uses bounded numeric Retry-After or 60s, 401/402/403 use 300s. No replay of an ambiguous attempt. A later independent task observes the cooldown.

Sources checked 2026-12-15:
- https://docs.cloud.google.com/api-keys/docs/reference/rest/v2/keys/lookupKey
- https://docs.cloud.google.com/api-keys/docs/get-info-api-keys
- https://docs.cloud.google.com/billing/docs/reference/rest/v1/projects/getBillingInfo
- https://docs.cloud.google.com/billing/docs/how-to/verify-billing-enabled
- https://ai.google.dev/gemini-api/docs/billing
- https://ai.google.dev/gemini-api/docs/rate-limits

Google provides key ownership and billing metadata via authenticated Cloud APIs. Its rate-limit documentation points to AI Studio for project-specific limits and notes that actual capacity varies. No verified public endpoint for actual remaining Gemini Developer API quota was established here; do not label local counts as provider evidence. The automatic path requires a dedicated project kept unlinked from billing, and a read-only identity with apikeys.keys.lookup and resourcemanager.projects.get plus appropriate OAuth scopes. A cached or freshly read billing status is not an atomic lock against an administrator linking billing concurrently: the dedicated project's administrative control must prohibit linking during use. NEXUS must not possess billing-write privileges. If these conditions cannot be established, leave the route blocked. No actual Google metadata/inference call or operator credential inspection occurred here. Legacy M153 externally verified observation mode is still supported; it is not an automatic fallback for failed account verification.

## Once, on Windows–WSL (only after qualification GO)

Use the approved deployment of this candidate outside any worker workspace. Existing Python, Git, bubblewrap, OpenCode, and authenticated gcloud must be present in WSL. Verify actual binary provenance and version. Do not install anything as part of this mandate. Ensure the dedicated Gemini project has no billing account, the read-only Google identity can read key ownership and billing, the existing Gemini key belongs to it, and the selected local model/cap are permitted. Ensure the trusted bare mirror is NAZERA, and use the existing shared budget DB rather than silently starting a new allowance.

If an M153 host config already exists, preserve its mirror, workspaces, evidence, quota ledger, key path, STOP/PAUSE and authority expiry, without overwriting it:

```bash
python3 nexus_opencode_setup.py --config "$HOME/.config/nexus/opencode-operational.json" configure \
  --reuse-config "$HOME/.config/nexus/opencode-project.json" \
  --policy-sha256 ce4b55983fa7723ba55766383ee406d3e70e53c738f523a9a8f4024a245ae3a8 \
  --account-sha256 cd458e21b29e6983a0343ddc8743f7aaf6862eccb0d7fd119508b793f5773499 \
  --gcloud-sha256 "$APPROVED_GCLOUD_SHA256" --project-number "$GOOGLE_PROJECT_NUMBER" \
  --approve-project-export --confirm-dedicated-unbilled-project --metadata-authorized
```

Here the policy and account hashes are the actual tested file SHA-256 values; the gcloud hash is established from the independently approved local installation (real resolved executable), not guessed. The project number is the verified numeric Google project. The explicit flags record one-time operator approval of project/history export, dedicated nonbillable configuration, and live read-only metadata access; do not pass them unless authorized. The same setup does not itself call Google. Omit --metadata-authorized for purely offline development; such config must remain blocked for live calls. For a fresh config instead of --reuse-config, provide --cli (or approved opencode on PATH), --cli-sha256, --model (from existing PROBE_NAMES), --authority-expires, --mirror (or --init-mirror), --data-root / --budget-db as needed. The host can reuse GEMINI_API_KEY already available in WSL or --gemini-key-file pointing to an existing private mode-0600 file. No secret value in the command or JSON.

If the existing mirror is not populated, reuse --read-askpass or, instead, add --github-read-token-file pointing to a private 0600 file containing an existing NAZERA-only contents-read token. Setup generates a host-owned fixed-GitHub askpass without reading or embedding its value. This does not verify remote token permissions; qualify the scoped credential once. The existing exact-ref refresh broker uses it only against NAZERA. Never use an active checkout as mirror. If an empty mirror is created, it is not ready until an authorized exact-ref refresh. Actual GitHub fetch is not qualified here.

PowerShell, set the non-secret values once when launching NEXUS:

```powershell
$env:NEXUS_OPENCODE_WSL_ENTRY = "/home/USER/trusted/nexus/nexus_opencode_host.py"
$env:NEXUS_OPENCODE_PROJECT_CONFIG = "/home/USER/.config/nexus/opencode-operational.json"
# Ubuntu is default; override only if necessary:
# $env:NEXUS_OPENCODE_WSL_DISTRO = "YOUR_DISTRIBUTION"
```

The existing native/WSL transport is unchanged. Check the actual validated dispatch job offline:
```bash
python3 nexus_opencode_setup.py --config "$HOME/.config/nexus/opencode-operational.json" check /trusted/path/job.json
```
For the new account mode OFFLINE_PREFLIGHT_PARTIAL / ACCOUNT_METADATA_NOT_RUN_OFFLINE (exit 2) is intentional, with local source pin if present. It means no real provider verification, not failure of the local setup. Actual namespace/CLI isolation, WSL cancellation, actual account metadata and credential scope require machine qualification. No operator per-mission configuration or fresh JSON availability approval.

## One qualification sequence

From the deployed nexus directory, run the focused combined suites with a bounded watchdog:
```bash
timeout 150 python3 -W always::ResourceWarning -u -c 'import faulthandler,unittest; faulthandler.dump_traceback_later(45,repeat=True); unittest.main(module=None,argv=["unittest","-v","test_m155_host","test_m153_pilot","test_m153_host","test_m151_host","test_m149_engineering","test_m149_runtime","test_m147_project_adapter","test_m147_provider_workspace","test_m147_namespace"])'
```
A stack dump is diagnostic, not a test failure. Do not weaken assertions. The combined local run completed; see evidence for the outer runner's exit-status limitation and historical hangs. No root cause of a persistent hang was proved.

Then, ONLY after the real-machine pilot is authorized, use the existing M153 sample.py pilot through the validated Coordinator route during verified Codex cooldown (not directly bypassing NEXUS):
```text
NEXUS_ENGINEERING: {"source_ref":"candidate/f12-rc3-m151-executor-integration","source_commit":"847b55b554bba44ed23d1b6959246482c65d1943","source_path":"nexus/qualification/nx_e2/input/sample.py","source_blob":"1ad07a75bbabad4c9ce8e4cdb143180541ea3cd2","delivery":"LOCAL","tests":[["python3","-B","-c","import runpy; total=runpy.run_path('nexus/qualification/nx_e2/input/sample.py')['total']; assert total([])==0; assert total([1,2,3])==6; assert total([-5,2])==-3"]]}
Correct only the synthetic sample's total() function. Inspect source and diff, run prescribed tests, retain local result and report actual evidence. No commit, push, install or production changes.
```
Set refresh_source:true only if necessary and authorized. Exact pin must still match. Expect baseline 1, final 0, real CLI exit 0, exact source/blob receipt, one-file diff SHA-256, retained workspace, no commit/push, verified journal; capture provider actual response/local usage and isolation. Then send a second independent fresh-ID LOCAL task with Codex still cooled, e.g. diagnostic original sample. Verify no repeat approval and no Codex relaunch, both results through Core, and recovery after restart using the existing M153 recover_host API. Do not claim real Gemini capability from the fixture. The M154 Core caller and full checkout qualification remain its responsibility.

Disposition: last host development candidate; review and real-machine qualification, no live GO, no release, no install, no live metadata/inference or real GitHub adapter push.
