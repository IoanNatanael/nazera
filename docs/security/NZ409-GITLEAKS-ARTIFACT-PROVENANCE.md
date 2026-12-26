# NZ409 Gitleaks v8.30.1 Windows x64 artifact provenance

**PASS for archive-to-local executable identity and tagged configuration bytes. HOLD for effective runtime rules and scanner execution.** Learning OFF | Restricted | Free-only.

Product base `8703dc9226ce34424c425c6720dfe8b4ab91f865`. This report closes the archive comparison left open by the [accepted eligibility lock](https://github.com/IoanNatanael/nazera/blob/f768ca3d36dff192201f8eb8f102235095f44138/docs/security/GITLEAKS-8.30.1-ELIGIBILITY-LOCK.md) at commit `f768ca3d36dff192201f8eb8f102235095f44138`, blob `1ad7cfb1927e5219da5ecc1bf998b622685267fd`. The lock and product are unchanged.

## Observed bytes

| Source | Bytes | SHA-256 |
| --- | ---: | --- |
| [gitleaks_8.30.1_checksums.txt](https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_checksums.txt) | 999 | `061476c21adaf5441516f96f185c1a4706a83cd6329b9b38762271b3d4a52fae` |
| [gitleaks_8.30.1_windows_x64.zip](https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_windows_x64.zip) | 8438883 | `d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e` |
| [config/gitleaks.toml](https://raw.githubusercontent.com/gitleaks/gitleaks/refs/tags/v8.30.1/config/gitleaks.toml) | 97731 | `e163e53b9e7e8a8511e77271e2b323ed057759542a6d988258afe3a1fa329caf` |
| ZIP member `gitleaks.exe` | 22575104 | `17157e2ee8b76fc8b1d8bee607a250e34b8a8023c8bc81822d4b5ee4d78fcb7c` |
| Existing local `gitleaks.exe`, independently read | 22575104 | `17157e2ee8b76fc8b1d8bee607a250e34b8a8023c8bc81822d4b5ee4d78fcb7c` |

Anonymous HTTPS reads used the exact URLs above. Both release redirects went to GitHub's `release-assets.githubusercontent.com` asset delivery path. The tagged source was read directly. Each response was bounded to the pinned size plus one overflow byte and required exact length and digest. The verified checksum file contained one exact Windows archive entry matching the measured ZIP digest. The Git blob ID computed over the unmodified TOML with its Git header was `256f64790ea6d954f0041024be2938089ae1e7a7`.

The ZIP directory contained three unique top-level names. Only `gitleaks.exe` was streamed to EOF in 64 KiB chunks under a 32 MiB limit. Its observed length matched the directory. Neither `LICENSE` nor `README.md` was decompressed. No member was written or launched. Only the three verified upstream files were staged privately and read back byte-for-byte, with the TOML stored as `gitleaks.toml`.

## Remaining decision

These checks establish byte identity against the accepted pins. They do not establish which rules are embedded, loaded or overridden at runtime. No installation, replacement, PATH or configuration change, qualification run or product/client scan occurred. The mandatory redacted publication gate is separate from qualification evidence.

Next, under separate approval, bind the verified executable and TOML to the effective rule inventory. Require evidence of the selected configuration and rule IDs, account for ignore and baseline inputs, and reject unexpected overrides or unresolved differences before accepting runtime equivalence.
