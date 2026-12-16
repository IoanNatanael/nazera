# M165 — Native Antigravity host wiring and offline qualification

**PARTIAL / activation NO-GO.** Issue #112. Exact starting M164 7934082796effe3e930f4fec327e51e9521e09aa, tree d05ee76458340c808b8f2abb8014505900df9d2f. Code/fixtures head 8562a08163f12dac2a8fd9a965240a6e9835e7c3, tree 349eec6efcbcef0f2a3ef413ef063212eed3a0bc. This document-only successor does not change those exercised sources.

## Delivered

- Existing experimental route and attempt owner: Codex → Antigravity → OpenCode → Ornith, default disabled. Preflight requires current positive balance of the selected trusted model family, LOCAL exact source pin and test argv, no implicit source refresh, existing restrictions and a trusted native authority/evidence-root resolver. A quota observation or operator setting alone cannot grant admission. Host rechecks authority and deadline; existing combined STOP/PAUSE passed to launcher and test commands.
- Actual host composition calls M164 headless_argv/run_windows, existing mandate, prepare_clone, Result and Attempt. Pinned mirror clone, separate work/evidence roots, no remote; Windows Git path/environment optional in existing clone helper with only essential environment keys (legacy call path unchanged). Host snapshots regular single-link files and Git metadata; does not execute Git against the agent-mutated checkout. LOCAL verification rejects metadata/HEAD/ref changes, observes baseline and final test exits, actual requested file change and file-hash delta, and checks tests did not change the tree. Agent output or exit zero alone cannot succeed. Generic test success is host-observed, not independent task acceptance; the synthetic oracle checks exact expected bytes and behavior independently of mutable test files.
- Durable attempt claim before project commands; exact full job SHA256, existing events/final/seal, sanitized bounded evidence and read-only recovery of verified/partial results. Duplicate or incomplete journal never relaunches. Uncertain effects, stop, malformed output, unverified receipt, or failed tests do not fall through. Existing controller records RESULT_READY only after exact sealed verification, including read-only crash-window reconciliation before controller result persistence. No second database/router/service/scheduler/Ubuntu. GIT publication remains outside scope.
- Unresolved real native prerequisites are intentionally explicit: resolve_authority() and evidence_root() return None in unmodified production code. No switch, fixture, CLI prose or self-consistent seal can grant actual launch/recovery before the verified native scope/account/evidence root is bound. This is now a wired and exercisable composition, **not an operationally admitted live AGY executor**. The fixture injects trusted synthetic capability, exact fake CLI argv and disposable evidence root in-process only; not a production permission mechanism.

## Observed offline evidence

Linux Python 3.13.5, Git 2.47.3; no full checkout in container (GitHub DNS resolution failed). Reconstructed exact complete host, executor, workspace, Attempt, native, quota, redaction and three test modules; Result/ID/HEX/_valid_branch and mandate were copied from exact source projections, not full host/project modules. Real disposable bare Git mirrors, clone, separate worktree, actual Python test/agent fixture subprocesses, file bytes/hash checks, sealed filesystem journal. Linux-only fixture runner is not the Windows Job Object and does not qualify containment or billing.

    python -B -m unittest -v test_m165_antigravity_host test_m164_native_antigravity test_m161_antigravity_contract

Final observed 24 cases, 20 PASS, 4 Windows-only SKIP/NOT_RUN, 0 failures, 14.661s, exit 0. M165 host 9/9 (including exact synthetic correction: baseline [1] -> final [0]; duplicate read-only verified recovery and corrupt/changed identity rejection; success claim without edit; wrong bytes/final failure; malformed stream partial; unavailable authority/pre-cancel; selected-family and disabled/stale admission; actual changed protected HEAD rejected despite fake child exit zero; incomplete journal; STOP/PAUSE subcases preserving actual partial edit). M164 portable 4/4, Windows four NOT_RUN. M161 contract 7/7. Earlier protected metadata fixture used fragile newline escaping; final fixture uses repr(bytes), asserts the actual successful child observation, changed HEAD bytes and corrected file, and was rerun with exact final blob.

Exact locally exercised full-file Git blobs: host 667e362c494f9ba3195daafafbe4adff957fcee0; executor d3294b660455b11777e390c626eeee6136ceefd5; workspace 73e56d62c259b8d848abdccf461aadbfba25d6c8; attempt bf9262630ee29ba62160746aedd7bd3f9c7941de; native b1d52fef2ae8c0a6f54c74e5e0a7d1a2877b4587; quota f6a9a7c53b2bcc9538053da8f8053dcd5e1f7982; redaction d68a08859ea6bf812073ae7a098bd856be46c1ae; M165 host tests be1fc3455d6e535bbaa1539b0598800b5023898c; M164 tests 941a8dbc3b7be32e2ae6fb7be959d4ee7f83a22a; M161 contract fc10843358e784047e4cd9d04a3c44fa6354de80.

NOT_RUN: three new actual-controller/store cases in test_m165_antigravity_controller, nine existing M161 integration cases, focused existing fallback-order/integrated-core suites, real Windows Job Object, real agy 1.5.31 headless protocol, native ACL/effective account/paid-route/containment, full operational path. No inference, paid call, production write, CI dispatch, main merge or release. No unrelated Q2 rerun. M163 host/relay/runtime/ledger unchanged; no claim of rerun of Q4.

## Operator — focused native Windows offline qualification

From an existing local Git checkout, in a disposable PowerShell session with installed Python and Git. Fetch only the candidate; compare the exact HEAD to the published M165 report before extraction. No production NEXUS instance or real provider invocation.

```powershell
git fetch origin candidate/f12-rc3-m165-antigravity-wiring
$sha = (git rev-parse FETCH_HEAD).Trim()
$sha # compare to exact Project Control candidate HEAD
$root = Join-Path $env:TEMP ('nexus-m165-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root | Out-Null
git archive --format=zip --output="$root\source.zip" $sha nexus
if ($LASTEXITCODE -ne 0) { throw 'archive failed' }
Expand-Archive "$root\source.zip" -DestinationPath $root
$env:NEXUS_USER_DATA_DIR = "$root\user-data"
$env:HOME = "$root\home"
$env:USERPROFILE = "$root\home"
New-Item -ItemType Directory -Path $env:HOME | Out-Null
Set-Location "$root\nexus"
python -B -m unittest -v test_m165_antigravity_host test_m165_antigravity_controller test_m164_native_antigravity test_m161_antigravity_contract test_m161_antigravity_integration test_f12_rc3_fallback_order test_f12_rc3_m152_integrated_core
if ($LASTEXITCODE -ne 0) { throw 'M165 qualification failed' }
```

Require all applicable tests PASS, with only explicit non-Windows guard skip on Windows as appropriate; the four Windows native cases must actually run. Record exact counts, output and SHA. No skip counted as PASS. The M165 fixture uses actual M164 Windows process-tree primitive when os.name==nt, fake Python CLI only; synthetic authorization cannot be reused for a real agent.

## Remaining real native gate (read-only checks first; separate authority implementation/review)

Use a normal operator PowerShell (not the synthetic HOME session), no agent prompt:

```powershell
$agy = (Get-Command agy -CommandType Application -ErrorAction Stop).Source
Get-FileHash -Algorithm SHA256 $agy
& $agy --version
& $agy --help
& $agy usage --json
& $agy models
& $agy mcp list
& $agy plugin list
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' | Select-Object DisplayVersion,CurrentBuild,UBR
```

Inspect installed account/profile, effective permission and sandbox posture, useG1Credits=false, absence of BYOK/paid fallback, exact model family, trusted executable hash and current included quota. Do not send credentials, full config or paid test requests. Establish native process/account filesystem and network scope for agent and test commands, protected mirror/evidence/runtime/other projects/secrets, no remote publication, existing standing source/branch/data authority, STOP/PAUSE and deadline. Verify the journal root is host-owned and not agent writable; the hash seal is not an ACL substitute. Job Object is lifecycle control, not a filesystem sandbox. Use isolated synthetic canaries; no real secret exposure. If the existing native account/ACLs cannot enforce these boundaries, report the demonstrated capability gap and only the smallest viable remedy. A real resolver must bind this evidence, current authority and exact model quota and preserve read-only historical root identity after authority expiry; neither fixture nor unchecked settings are a production grant.

After actual offline Windows PASS, independent SECURITY review and operator approval, a separate real admission implementation/qualification and unique free LOCAL pilot remain required. Use the existing pinned synthetic sample, independently failing baseline, exact correction and passing independent tests, no commit/push, exact job/seal; check disallowed outside-scope canaries and cancellation. Do not replay unknown attempts. No production activation from M165.
