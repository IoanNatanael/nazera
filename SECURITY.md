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
