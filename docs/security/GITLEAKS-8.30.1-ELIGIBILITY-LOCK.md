# Gitleaks 8.30.1 eligibility lock — coordinator evidence, 27 December 2026

Basis: exact NZ380 candidate `5a352e4464de5a44475d4c2800e15102220cbed2`, NZ375 contract, and NZ385 static acceptance. This replaces the need for the withdrawn, unexecuted NZ387 research mandate; it does not claim that executor ran. **GO_DOCUMENTED_ELIGIBILITY / HOLD_REAL_ADAPTER_EXECUTION**.

## Upstream and local identity

| Evidence | Exact value / disposition |
|---|---|
| Upstream release | [v8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1), published 2026-03-21 02:17:58 UTC, tag release identifies commit prefix 83d9cd6 |
| License | [MIT at exact tag](https://github.com/gitleaks/gitleaks/blob/v8.30.1/LICENSE): use and redistribution permitted without license fee, subject to notice conditions; standalone CLI only, not a hosted service/action entitlement |
| Linux x64 archive | SHA256 `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb`, 8,230,402 bytes |
| Windows x64 archive | SHA256 `d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e`, 8,438,883 bytes |
| Published checksum asset | SHA256 `061476c21adaf5441516f96f185c1a4706a83cd6329b9b38762271b3d4a52fae`, 999 bytes |
| Default rule source | [config/gitleaks.toml at v8.30.1](https://github.com/gitleaks/gitleaks/blob/v8.30.1/config/gitleaks.toml), Git blob `256f64790ea6d954f0041024be2938089ae1e7a7`, 97,731 bytes, SHA256 `e163e53b9e7e8a8511e77271e2b323ed057759542a6d988258afe3a1fa329caf` |
| Existing Windows executable | SHA256 independently read from local Gitleaks executable in PATH: `17157e2ee8b76fc8b1d8bee607a250e34b8a8023c8bc81822d4b5ee4d78fcb7c`; matches NZ386 reported 8.30.1 executable hash. Version was reported by NZ386, not reexecuted by coordinator. |
| Archive-to-executable provenance | PARTIAL: no independent extraction/comparison against official compressed archive in this assessment; hash of archive is not the hash of extracted executable. |

Release asset names, sizes and digests were independently read via the [official release API](https://api.github.com/repos/gitleaks/gitleaks/releases/tags/v8.30.1); the tagged rules file was retrieved as text from the official GitHub contents API and hashed without running it. No binary or archive downloaded. The checksum asset itself was not read; its API digest is metadata only. The Linux archive hash equals the existing NAZERA workflow pin.

## Existing product precedent versus required eligibility

At NZ380, [quality.yml](https://github.com/IoanNatanael/nazera/blob/5a352e4464de5a44475d4c2800e15102220cbed2/.github/workflows/quality.yml), blob `1d8e56371f115e76149161288f21a8b7771de3b3`, uses a complete checkout, read-only permissions, archive hash check and a redacted local history scan over all refs. This is a CI precedent, not authorization for new downloads, product runtime or equivalence of bounded outgoing-commit scans to full history.

The [exact tagged CLI documentation](https://github.com/gitleaks/gitleaks/blob/v8.30.1/README.md), [Git command](https://github.com/gitleaks/gitleaks/blob/v8.30.1/cmd/git.go) and [Git subprocess implementation](https://github.com/gitleaks/gitleaks/blob/v8.30.1/sources/git.go) support local repositories: the scanner consumes Git-generated patches. This establishes local CLI feasibility and no license/account requirement for the standalone binary, not a verified absence of network access by every dependency or Git configuration. Require a fully present, independently pinned Git object inventory, no lazy fetch/remotes/hooks or uncontrolled Git config, positive external egress denial, trusted fixed executable and clean environment. Reject missing/shallow/partial scope rather than claim full coverage. Do not select arbitrary flags, project scripts or caller-defined targets. No scanning other repositories or live user files.

## Redaction is not a privacy boundary

The exact [report finding implementation](https://github.com/gitleaks/gitleaks/blob/v8.30.1/report/finding.go) masks the matched secret and replaces that secret within selected text fields, but other metadata may include author, commit message, path, fragments, and supplementary findings. Raw stdout/stderr and the complete report are therefore untrusted sensitive material even with full redaction. Never export or persist raw findings, snippets, arbitrary metadata or secret-derived fingerprints. Use only a bounded local parser and discard all unapproved fields. The [root CLI flags](https://github.com/gitleaks/gitleaks/blob/v8.30.1/cmd/root.go) and README also show configuration precedence, ignore/baseline controls, size skips, diagnostics and timeout options: actual effective rules, configuration/ignore inputs and coverage must be explicitly pinned. Reject unapproved overrides, baseline suppressions, unresolved coverage, diagnostics servers and silent partial results.

## Smallest next worker slice

Implement only an offline typed **Gitleaks evidence-to-Observation adapter** and focused tests, no scanner invocation. Fixed GITLEAKS 8.30.1, SECRETS, GIT_HISTORY; verified manifest/run/repository/candidate/inventory/rule/executable/coverage binding; independent host completion/cleanup evidence and bounded outcomes; no raw output echo and no autonomous execution authority. Fixtures include clean complete history, findings retained with opaque locally generated identifiers, malformed/oversize/unknown fields, nonzero/error/timeout, duplicate/unknown rules, partial history/skip/missing cleanup, mismatch and STOP. Distinguish tool exit and finding count from actual coverage; reviewed false positives use NZ380 separate bound reviewer records. Unknown = HOLD, never zero findings. Existing Gitleaks binary hash is a candidate pin, not proof that its embedded rules exactly match the tagged TOML; prove configuration binding before actual adapter execution.

Semgrep/pip-audit remain HOLD pending exact offline/free eligibility and advisory provenance. No DAST/fuzzing yet. Real scanner execution, process containment/watchdog, product or user-data scan, persistent run registry and release remain HOLD. No install, scan, paid call, external code upload, product launch, CI or merge performed. Learning OFF · Restricted · Free-only.
