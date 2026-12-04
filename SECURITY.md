# Security policy and threat model

NAZERA is experimental software, not a hardened multi-tenant service. The supported deployment is a trusted user's local machine, with HTTP bound to loopback. Do not expose it directly to the internet, LAN or a reverse proxy without a separate security review and authentication design.

## Boundaries

| Asset or boundary | Protection | Residual risk |
|---|---|---|
| API credentials | Local storage; DPAPI on Windows for supported credentials; no keys in Git | Same-user malware or an administrator can access the user context. DPAPI is not protection against the running user's compromise. Non-Windows credential behavior must be assessed separately. |
| Local HTTP | Loopback, token checks for protected mutations, restricted file access, isolated attachment responses | Browser or local-process compromise remains possible. |
| AI decisions | Validated JSON actions, exact authorized routes, budget reservation, allowlisted capabilities | Prompt injection, incorrect conclusions, semantic replay and unauthorized disclosure through user-approved cloud routes remain risks. |
| Python Lab | Local Docker endpoint and image ID fixed per run, non-root, read-only rootfs, network disabled, resource caps and restricted mounts | Container/kernel escape and supply-chain vulnerabilities are possible. Image identity records provenance only. |
| Native solvers | Fixed numerical templates, subprocess arguments without shell, filtered environment, temporary working directory and time/resource monitoring | Trusted local executable and library code run with the user's OS privileges. They are NOT sandboxed; termination and disk limits are best effort. |
| OpenFOAM | Local Docker context, pinned local image ID, no network or host mounts, restricted process | Image/daemon/kernel trust and cleanup failures remain. |
| Data and artifacts | Explicit public-source permission, handle-based publication for native results, verified manifests, bounded excerpts and persistent checkpoints | The workspace depends on the integrity of the local user account. Public-source requests expose query or coordinates to providers. Cloud approval may expose selected evidence. |
| Dependency chain | Pinned CI actions and Gitleaks checksum; optional lab version inventory and separate candidate build | Existing scientific image predates lock capture. Package-version pinning is not byte-identical reproducibility; base and wheel provenance need verification. |

Never treat model output, webpages, PDFs, retrieved memory or third-party contributions as trusted executable instructions. Do not automatically install dependencies, enable billing, bypass permissions or grant a model a Docker socket or shell.

## Public repository

Do not publish secrets, private prompts, user data, raw benchmark answers, databases, local binary installs, or future blind test fixtures. Scan staged changes and all reachable Git history before push. Gitleaks does not cover every secret, issue comment, artifact, log or historical copy. Inspect those separately. If a credential was exposed, revoke/rotate it with its provider; deleting a commit alone is insufficient.

CI uses pull_request, not pull_request_target; hosted disposable runners, read-only contents permission, no secrets and no AI inference. Do not switch to privileged untrusted PR execution or a self-hosted runner connected to personal files.

## Report a security issue

Do not post exploit details, credentials or sensitive evidence in a public issue. Use the repository's private vulnerability reporting under Security if enabled. If unavailable, open a minimal public issue requesting a private contact channel without exploit details. Provide affected commit, environment, minimal synthetic reproduction, impact and proposed remediation through a private channel. Never test against other users' accounts or production data.

Private vulnerability reporting, Dependabot alerts and security updates, secret scanning, and secret push protection are enabled on GitHub. The main branch requires a pull request, an up-to-date branch, and the GitHub Actions `Quality gate`, including for administrators. There is no guaranteed response SLA for this experimental project.

## Supported versions

Only the current stable release and explicitly reviewed candidates are targeted. Check PROJECT_STATUS.md. Report vulnerabilities even in historical releases if they might affect current code; do not assume earlier versions receive patches.


## Candidate-only v0.12.4 restrictions (override historical descriptions above)

Do not enable Python Lab, OpenFOAM, POSIX native execution, Codex/Claude CLI, opaque binary exports or lesson promotion in this candidate. Fixed synthetic Docker probes are not permission to execute generated code. Explicit approved trusted-native Windows templates are not a sandbox. Exclusive cooperating profile ownership is not protection against arbitrary same-user native code. Missing/inconsistent security/related quota anchors deny; never delete anchors or reset stop to work around denial. Backup databases and anchor/stop/journal state together, with the owner stopped, under separately approved recovery procedures. An independent persistent stop signal is available for synthetic qualification; it does not certify remote cancellation. No real credentials or production profiles in tests. Exact known-secret filtering is not semantic DLP or content-aware archive scanning. See [compliance matrix](docs/infrastructure-compliance-v0.12.4.md).


## Corrective implementation handoff — 2026-12-05

Code target `97103b5702f2203b635df2f0ce51d20e40705be1` — [CI PR 47448701713](https://github.com/IoanNatanael/nazera/actions/runs/47448701713); All five PR jobs verified PASS on this exact code SHA. The documentation-only descendant is not a new code target.

The prior code checkpoint `7239aaae0ba464f5cb0f057711d33bc35e410825` passed both push/PR CI (47447894090, 47447900047); 292 tests on both Windows configurations, 287 passed + 5 skipped on Ubuntu, autonomous selftest 8/8. Corrective commits after the original audit: 69dc0c2, 945aedb, cdf9771, ee3e502, 63d7eb4, a2ef60b, 1f827da, a85b496, c34df27, 7239aaa, b7874a8 and 97103b5. Intermediate CI failures were conservatively retained, including the old lab fixture expecting paths instead of bytes and the old over-limit log fixture expecting a truncated file instead of withholding. No force push.

See the [AUD-I-01–10 and ST-01–44 matrix](docs/infrastructure-compliance-v0.12.4.md) and [isolated CMD runbook](docs/hardening-local-qualification.md). NO-GO for merge, release, integral runtime qualification and Learning integration. Restricted re-audit only. Python Lab production, OpenFOAM, POSIX native, Codex/Claude CLI, opaque binary exports and lesson promotion remain blocked. Core Iteration 3 remains separate. No personal profile or actual inference accessed.
