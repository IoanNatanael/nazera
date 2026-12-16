# M159 — Windows-native quota ledger ownership

**Disposition: PARTIAL — candidate ready for targeted operator qualification, not live GO.**

Exact base 010259e01795b26e5777ca3e7139a4ed078f3c81 (tree 9d1ebc43184a81b323057a5d148513948dd6da5c). Code/test commit 3747cbc74619c4e3154bb9303266841e1ed69146 (tree ec1007ec7c675fb840ea3f93083e024b7a2c1aa4).

## Demonstrated defect and minimal correction

Issue #106 and Q3 evidence #103 (comments 7755138539, 7755155400) establish that Windows and WSL acquired BEGIN IMMEDIATE concurrently on the same disposable NTFS SQLite DB. Sequential access and integrity check did not establish safe concurrency. No production DB mutation occurred in that qualification. This is a mixed-OS ownership defect, not a Gemini quota or namespace defect.

Retain the existing Windows application ledger returned by aml.provider_budget.default_budget_path(), including any existing NEXUS_USER_DATA_DIR. The existing native ProbeBudget, agent_call / BEGIN IMMEDIATE, quota snapshot, daily-limit and cooldown tables remain authoritative. No copied counters, second allowance, migration, new SQLite schema, persistent service or listener. Cooldown functions are relocated verbatim (plus native-mount guard) from the relay into the existing budget module so the one-shot helper imports only quota code; relay reexports the same names. Native Windows application consumers continue using their existing native methods; native Linux deployments keep the existing native route.

Windows nexus_opencode_host._wsl supplies host-owned binding metadata separately from the original job (no credentials or mission-provided command/path). The fixed Windows interpreter and helper are identified by canonical paths and SHA-256, with matching budget/helper bytes on trusted Windows and WSL deployments. The configured WSL budget path must translate to the exact existing Windows ledger. Helper and ledger are outside mirror/workspace/evidence mounts. In WSL the host calls only the fixed native interpreter with -I -B and the fixed helper. Each process receives one bounded typed JSON request on stdin, performs exactly one operation and exits. Native helper refuses absent DB and uses mode=rw rather than recreating it. Five permitted operations: snapshot, cooldown, reserve, daily, observe; no arbitrary SQL, shell, URL, provider key, policy override or filesystem path in request. Exact protocol version, request nonce, operation and typed result checked; duplicate JSON fields and nonfinite numbers rejected. Nonce correlates reply, not authentication; the trust boundary is the independently trusted deployments and host-only launch.

Direct WSL SQLite access to non-native/shared mounts is blocked in existing ProbeBudget connection/read methods, usage, snapshot and cooldown read. WSL mount inspection resolves the configured path, including aliases; native Linux/WSL filesystem fixtures remain native. For a Windows-owned deployment, do not point WSL to a separate native Linux ledger. Windows launch supplies the mandatory exact binding to the existing Windows path; missing/mismatched path fails closed. Native standalone WSL setup/check against the Windows mount without the Windows binding is deliberately blocked; the production Windows entrypoint supplies binding automatically. Do not copy/migrate the existing DB to evade this.

Both engineering and text host routes use the same bridge for readiness snapshot/cooldown and transactional reservation; 429 daily limit / other cooldown / authentication rejection writes also use the native owner. The older Windows-hosted probe/agent/UI consumers remain native and use the same ledger. Existing per-mission cap and RPD/RPM/TPM checks are retained; Windows reads its current configured limits for actual reservation. A stale lower WSL account local-cap observation can conservatively block a job; it cannot increase the native owner's caps. No provider quota/billing proof is created by the bridge. Existing free-only checks, data policy, STOP/PAUSE, namespace launcher and attempt journal/identity remain unchanged. Recovery does not execute quota operations.

Transport has an 8s response budget, shorter if host cancellation/deadline, plus bounded 2s process wait; digest and path checks occur before launch. Timeout/nonzero/malformed/missing reply is not a reservation grant, not retried, no fallback to direct SQLite or inference. A native operation may have committed even if the response is lost: consumed reservation remains, no refund/replay. Killing WSL interop process is not proof of native Windows descendant termination; the helper is one-shot and existing SQLite lock timeout is retained. Real WSL behavior, including handle/argument transport and teardown, is an explicit gate.

## Observed focused tests

Linux 6.18.64 x86_64, Python 3.13.5. Exact connector source reconstructed locally and Git blob hashes checked. Disposable local SQLite only; no provider/network, production credential or ledger, no installation.

Final six exact-source focused tests (explicit unittest selections):
```text
test_existing_operations_and_concurrent_native_reservations ... ok
test_invalid_operation_and_missing_db ... ok
test_mounted_ledger_never_opened_directly ... ok
test_binding_path_and_hash_validation ... ok
test_reply_identity_and_ambiguous_reservation ... ok
test_bounded_transport_timeout_and_bad_json ... ok
Ran 6 tests in 2.743s
OK
EXIT:0
```
Actual native Linux SQLite connections competing for one job cap: one ATTEMPT_RESERVED, one AGENT_LIMIT; existing manual batch retained, one DB, daily/cooldown and typed snapshot readback. Mount table and translation simulated for WSL; assertions show no SQLite connect on shared mount. Tampered helper and incorrect binding denied. Real local subprocess substituted for Windows launch to test malformed/duplicate JSON and timeout; processes reaped. Lost response after actual committed reservation verified by subsequent native cap rejection, no retry.

Separate test of exact relay source:
```text
test_ambiguous_reservation_never_sends_or_falls_back ... ok
Ran 1 test in 0.011s
OK
EXIT:0
```
The unchanged RelayFailure exception definition was substituted into the unreconstructed adapter dependency; exact relay, transport, redaction and budget sources exercised. Mock outbound opener and direct native reservation assert zero calls on ambiguous reply. This is a focused isolated relay PASS, not a complete dependency-closure or host/router PASS. Syntax compile of bridge, budget, test and relay PASS.

Exact exercised Git blob identities:
| Path under nexus | Blob SHA |
|---|---|
| nexus_ledger_bridge.py | 17e4f44d26c246ac9119d8611f5b1e7ceaa11d2d |
| aml/provider_budget.py | c2b59c8c3016f77ce269edc5848a2a547f633d9b |
| test_m159_ledger.py | d72d0875d9adf9e13a034a8d70a766111c943ddc |
| nexus_opencode_gemini_relay.py | a6dbe2a11534d133b53dfe4f7b67893e394eed41 |
| nexus_provider_transport.py | e12e2e6f6815843b282aa8b48a6544285f08ca39 |
| nexus_redaction.py | d68a08859ea6bf812073ae7a098bd856be46c1ae |

Actual native Windows two-process concurrency, Windows→WSL→Windows qualification, full host/runtime integration and full Q2 rerun: NOT_RUN here. No actual Windows or WSL runtime in this environment. No claim that Q3 is resolved until those gates pass. Existing Q2 accepted base remains unchanged.

## Minimal practical qualification (after Project Control GO)

Use the exact authorized candidate/successor on trusted Windows and trusted WSL deployments, with the same tracked bytes for bridge and budget. If Git line-ending conversion changes these files, use an exact tracked archive rather than bypassing digest validation. No installation or PC configuration is part of this mandate. Existing interpreter, WSL distribution and deployed path are reused.

From **native Windows PowerShell**, in the trusted candidate's nexus directory, with the actual NEXUS Python interpreter (not a WSL python alias):

```powershell
# Verify HEAD against Project Control's exact authorized SHA first.
git rev-parse HEAD
# Set the existing trusted WSL deployment directory, not a model workspace.
$WslNexus = "/home/USER/trusted/nexus"
$Distro = "Ubuntu"
python -B -m unittest -v test_m159_ledger
if ($LASTEXITCODE -ne 0) { throw "M159 focused suite failed" }
python -B -m test_m159_ledger --windows-wsl $WslNexus $Distro
if ($LASTEXITCODE -ne 0) { throw "M159 Windows/WSL qualification failed" }
```

Substitute the real trusted WSL path and actual distro. If python is not the interpreter used by NEXUS, invoke its exact executable instead. Both commands use disposable fixture ledgers; no production DB access, no provider calls, no credentials. Second command requires existing native Windows Python with the same dependencies as NEXUS (including the existing ZoneInfo data in isolated interpreter), WSL interop, Windows-local temporary filesystem and exact deployed source. It uses configured existing Gemini local caps solely for a synthetic reservation; if caps too low the fixture reports failure, do not increase production quotas to make it pass.

Expected actual gate: 7/7 focused tests; then two concurrent native Windows one-shot processes produce exactly 1 ATTEMPT_RESERVED / 1 AGENT_LIMIT. WSL direct mounted SQLite denied; WSL bridge sees same prior job cap, reserves exactly one fresh job, writes daily/cooldown; Windows native readback sees exactly 2 reservations and DAILY_LIMIT_OBSERVED, shared cooldown, original manual batch unchanged, integrity_check ok. WSL binding goes via command-line JSON (same form as operational launch), actual helper invoked through interop; no direct WSL sqlite. The test removes its own disposable fixture after completion. Capture stdout/stderr/exit and exact SHA; failure is not PASS. A real Windows/WSL fixture is not included in Linux Q2 suite because it requires native Windows; the deterministic suite is added to existing qualify_rc3 only. Retest the relevant M155/host route in the existing isolated qualification after integration and independent audit.

## Scope / review

Files changed only: provider_budget, relay, runtime, host, small host-only bridge, focused test and qualification suite registration. No change to Core, Browser, worker, isolation flags, account/billing policy, attempt/recovery, provider limits config or Antigravity. Checked .github/workflows/quality.yml: pushes only main/feature/**, PR targets main/feature/**, manual dispatch; candidate branch does not trigger those paths. No CI dispatched. No main merge, release, actual metadata/inference call or real ledger writes.

Independent SECURITY delta review remains required before integration/live acceptance, particularly path/code binding, Windows interop isolation and ambiguous reservation handling. This candidate is not an independent security acceptance.
