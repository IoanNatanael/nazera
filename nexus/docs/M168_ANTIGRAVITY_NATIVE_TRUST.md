# M168 — Antigravity native trusted-user admission

**Candidate only; no live inference or production activation.** Exact M166 parent: `20baed4bd9e3a0bdffff741f74b6d71de11530e1` / `22bff4e79e7dd2c79267ba02af6dc1ef60cb4dce`. Tested code/fixture head `847f06a1b9c48964e0809be0c42b6f203d5b8acf` / `84af48f6c979c32a7b52815bc7f8ad3963bc02a0`. Issue #115 supersedes only the mandatory OS containment criterion of M166 F01. M167 is not merged or modified.

## Delivered

- `resolve_authority()` now returns an actual NativeAuthority for a valid native standing LOCAL binding, not a dormant stub. One-time native projection of existing standing project authority (`NEXUS_AGY_NATIVE_CONFIG`), no new quota/evidence registry, account, sandbox, VM, service, or repeated approvals. Explicit trusted-user mode, personal Google OAuth/included allowance consent, exact approved CLI version/hash, canonical profile, Git identity, authorized source refs/branch prefix, pinned LOCAL source, deadline, data/export policy and test argv. No implicit Git publication/refresh. No administrator elevation. This candidate does not change existing OpenCode configuration or any `nexus_opencode_*` source.
- The existing Antigravity quota owner reads the exact CLI identity with the same allowlisted native environment/profile. Positive cached quota remains routing evidence, not launch authorization. On actual dispatch and after baseline tests, the native host uses bounded read-only `login --status`, `models`, `plugin list`, `mcp list`, `usage --json`: current login status, exact selected model, reviewed inventory/status fingerprints and positive Gemini family balance must match. No prompt, login initiation, installation, or provider inference in these probes. Config/profile/executable changes, expiry and STOP/PAUSE revoke execution. The raw account/plugin outputs and credentials are not retained or returned. Environment allowlist excludes API keys, Git tokens and arbitrary overrides; known paid/BYOK/ADC settings are denied, and existing session settings explicitly set `useG1Credits=false` and `modelProvider=''`.
- Reuse the M164 launcher/Job Object, M165 independent host file/test validation, existing clone provisioner, standing policy signature/name rules and Attempt journal, and M166 durable per-attempt STOP/PAUSE fence. Native evidence root is resolved read-only from the existing user-data/orchestrator-data area independently of current grant/account/quota; recovery after expiry/config removal does not renew authority or launch. Root must match existing controller store for native admission. Existing exact attempt identity, seals, no duplicate execution, unknown-effect nonfallback, and Codex → Antigravity → OpenCode → Ornith remain. Existing experimental setting remains disabled by default.

## Explicit trust boundary and defensive review

Operator accepts the existing user's filesystem capability for Antigravity only. Job Object is process lifecycle control; ordinary user permissions still apply, but the agent/test processes share the host token. The journal and hashes are host-observed integrity, not tamper-proof against that user/process; evidence is labeled `HOST_OBSERVED_SAME_USER`. The LOCAL mandate forbids unrelated data access/export, paid APIs, credential access, protected refs, publication, elevation and control changes. These are authorization rules, not an OS confinement claim. The project/history scan is bounded signature/name defense-in-depth, not comprehensive DLP.

Free-only is implemented using documented session controls, known alternate-route denial, personal included-account standing consent, actual status and fresh applicable quota. `agy login --status` establishes signed-in status by exit code; it may not identify a unique account or plan. The operator must verify the actual personal account/plan and enabled plugin/MCP capabilities once at native setup. A fingerprint detects a changed observed output, not every possible account switch or plugin capability change; it is not cryptographic billing proof. A trusted same-user process could access credentials or change state outside NEXUS, and no new OS boundary is claimed. No proof of the real installed effective account/plan/plugin behavior or actual no-charge execution is manufactured. Any unsupported CLI read-only command or denied action remains a blocker; never bypass permission prompts. Existing `accept-edits` and supported sandbox/tool mode are retained, not an additional sandbox. Headless may soft-deny some tools even with exit zero, which is not sufficient for success. Separate native review and real LOCAL pilot approval remain mandatory.

Official references checked on 2026-12-17: https://antigravity.google/docs/cli/reference/ (session settings, login status, models/plugins/MCP/usage); https://antigravity.google/docs/cli/headless/ (headless permissions and model selection); https://antigravity.google/docs/install/?tab=cli (OAuth, API-key and ADC modes); https://antigravity.google/docs/settings/?tab=cli (credits/default provider). Installed 1.5.31 semantics still require local verification.

## Focused observed evidence

Linux Python 3.13.5, Git 2.47.3. Full Git checkout unavailable (GitHub DNS resolution failed in runtime). Reconstructed exact changed source/fixture blobs, existing native/attempt/workspace/policy/redaction modules and M165 host fixture; mandate and project Result/identity validators are verbatim source projections, not full checkout. Fixture uses real disposable Git clone/history, actual file mutation/test subprocesses, native resolver, real quota parser and journal; CLI metadata and model process are synthetic; Windows guard substituted on Linux. No actual AGY or provider calls. Final command:

```text
python -B -m unittest -v test_m168_native_trust test_m164_native_antigravity test_m161_antigravity_contract
Ran 23 tests in 7.950s
OK (skipped=4)
```

19 PASS / 4 Windows-only NOT_RUN / 0 failures. M168 native binding 8/8; M164 portable 4/4; M161 contract 7/7. Baseline [1] -> final [0], actual expected file bytes, source unchanged, recovery after expiry and config removal, changed identity/tampered journal refusal, no duplicate launch, wrong account/model/plugin/quota and paid route denial, STOP before launch and after baseline, exact store root, sanitized telemetry. An intermediate regression in two existing telemetry contract tests was found and fixed by reusing `_trusted_cli` and testing explicit sanitized env/cwd; final suite PASS. Syntax compile of changed Python implementation and M168 test PASS. M166 STOP/PAUSE crash-window and M165 no-stop full-controller tests NOT_RUN here (full dependency closure unavailable); their files and implementation remain unchanged. No unrelated 60-case rerun. Actual Windows Job Object, installed AGY read-only protocol, and live account/charge behavior remain NOT_RUN for M168.

Exact exercised changed blobs: admission `b396a95d04ac77a6d4c9be6a0912db98d66db0e1`; executor `50015fb1240e85559eed8cb4a338d5b686d1aa9b`; host `2fc78742a45853fe36e8369d1226a5aac290d210`; native `5d944b7b680a48d0c7b0b7be6669fade20b44092`; quota `9e511eca7b331bd07a13445f1e1223ce6f3dfc91`; M161 test `4503bebe1005062ebaf1fd095c09605c5a39d7e1`; M164 test `5bff7f23a05beab68dfab4f3eaa373ffdc29e619`; M168 test `f4ca9d1f9b5cf1964620c53aff035640e7ac449e`. Existing attempt `bf9262630ee29ba62160746aedd7bd3f9c7941de`, workspace `73e56d62c259b8d848abdccf461aadbfba25d6c8`, standing policy `dd7367b873689648ad19e7e1276253115e5c4eca`, redaction `d68a08859ea6bf812073ae7a098bd856be46c1ae`, M165 host fixture `be1fc3455d6e535bbaa1539b0598800b5023898c`.

## Operator — focused offline qualification

From an exact disposable Windows archive of the candidate, no active production controller. Run:

```powershell
cd nexus
python -B -m unittest -v test_m168_native_trust test_m164_native_antigravity.ArgsTests.test_explicit_fixed_protocol test_m161_antigravity_contract test_m166_stop_recovery test_m165_antigravity_controller.ControllerTests.test_crash_window_recovers_without_redispatch
```

All applicable cases must pass; record exact SHA and output. M168 synthetic child executes using native Job Object on Windows; metadata and model remain synthetic. STOP and PAUSE crash-window tests are the actual existing F02 tests. Do not rerun unrelated 60 cases.

## Operator — one-time native setup (only after separate authorization)

Use the existing normal Windows account, normal PowerShell, existing local profile and installed 1.5.31. Do not paste credentials or account identifiers into GitHub/chat. Review account/plan and plugin-provided capabilities locally (direct MCP list alone is insufficient). Use existing native CLI pins, or set process-local pins from the exact already approved installation:

```powershell
$env:NEXUS_AGY_QUOTA_EXE = (Get-Command agy -CommandType Application -ErrorAction Stop).Source
$env:NEXUS_AGY_QUOTA_VERSION = '1.5.31'
$env:NEXUS_AGY_QUOTA_SHA256 = (Get-FileHash -Algorithm SHA256 $env:NEXUS_AGY_QUOTA_EXE).Hash.ToLowerInvariant()
if ($env:NEXUS_AGY_QUOTA_SHA256 -ne '398ebccb80f95b5f181b8217efaa871d32ef98b4675b1d1188327102325e9c8b') { throw 'Unapproved CLI identity' }
& $env:NEXUS_AGY_QUOTA_EXE --version
& $env:NEXUS_AGY_QUOTA_EXE login --status
& $env:NEXUS_AGY_QUOTA_EXE plugin list
& $env:NEXUS_AGY_QUOTA_EXE mcp list
$facts = python -B -m nexus_antigravity_admission --review-native | ConvertFrom-Json
$facts # hashes and quota only, no account text
```

Require `REVIEW_NOT_EXECUTION_AUTHORITY`, `POSITIVE_BALANCE`, approved personal OAuth included account, no paid/BYOK/ADC or unapproved plugin route. The review does not itself admit an agent. If the installed command fails or status output cannot bind the reviewed profile reliably, stop and report that specific limitation; do not guess an unsupported flag.

Create one native host-config projection of the existing standing project authority outside the mirror/workspace/evidence/runtime. Do not copy OpenCode provider credentials, modify WSL config or create a quota ledger. Use existing approved native local NAZERA mirror, native working directory and existing controller data root. The following is a template, not a production command already executed. Supply the actual existing approved paths and preserve the original authority expiry/ref/prefix constraints; never extend them silently.

```powershell
# Set these from the EXISTING operator-approved configuration:
# $mirror, $workspace, $stop, $pause, $approvedRefs, $approvedPrefixes, $authorityExpires
$data = if ($env:NEXUS_USER_DATA_DIR) { $env:NEXUS_USER_DATA_DIR } else { Join-Path $env:LOCALAPPDATA 'NEXUS' }
$evidence = Join-Path $data 'orchestrator-data\engineering-evidence'
$git = (Get-Command git -CommandType Application -ErrorAction Stop).Source
# Provision the approved workspace/evidence directories once, if absent; never replace existing data.
# Verify mirror is the authorized local project and all paths are canonical/distinct.
$cfg = @{
  repo='IoanNatanael/nazera'; standing_project_authority=$true; policy_mode='STANDING_LOCAL_V1'
  project_export_authorized=$true; free_only=$true; native_trust='NATIVE_TRUSTED_USER_V1'
  account_mode='PERSONAL_GOOGLE_OAUTH_INCLUDED'; useG1Credits=$false; allow_git_delivery=$false
  model='gemini-4-hydrogen-low'; effort='low'; profile=$env:USERPROFILE
  mirror=$mirror; workspace_root=$workspace; evidence_root=$evidence
  git_exe=$git; git_sha256=(Get-FileHash -Algorithm SHA256 $git).Hash.ToLowerInvariant()
  stop_file=$stop; pause_file=$pause; authority_expires=$authorityExpires
  source_refs=@($approvedRefs); work_branch_prefixes=@($approvedPrefixes)
  login_sha256=$facts.login_sha256; plugins_sha256=$facts.plugins_sha256; mcp_sha256=$facts.mcp_sha256
}
# Save once to an operator-owned native config path; no overwrite of existing config.
# $env:NEXUS_AGY_NATIVE_CONFIG = <canonical path of that JSON file>
```

Launch the existing NEXUS process with the same native env/config only after qualification/PC GO; the existing `antigravity_experimental` setting remains off until that gate. No production config/toggle was written in M168. The same normal profile and approved configuration remain reusable; only an actual changed authority, executable, account/inventory evidence or expiry requires operator reconciliation. Real inference/first pilot, production/GIT delivery, main merge and release remain separate NO-GO gates. Independent SECURITY review remains required; the above defensive assessment is worker self-review, not an independent acceptance.
