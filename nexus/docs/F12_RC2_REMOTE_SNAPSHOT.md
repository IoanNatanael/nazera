# NEXUS — F12 RC2 source snapshot

2026-12-15. Previous development commit: 18584267b484eef7229eff2a464aea54034607d0.

This publication preserves the actual local candidate represented by the operator's archive nexus-v0.1(20261214-233643).zip (SHA-256 2479455cd011f884692c4d95693f7e861e2af462f929685d628b9121864c3dd4) plus NEXUS-F12-RC2-local-update.zip (SHA-256 67df8cb5fb8d5b4edef8265ad37a81fb408c803526542218ea7dc799a3137928). The local overlay was applied in memory; no runtime execution.

## Verification
23 changed/new source, dependency, test and RC2 documentation files are byte-identical to their local counterparts. The remote candidate tree was additionally reconciled against the combined local snapshot using sorted path and Git blob SHA manifests:
- All 214 non-benchmark Python files: 02573e4222ad65e8a9b51d096b59ca27016540d6.
- All 36 config and browser bridge files: df170f4cf3d2998d056815bfeb4f775570c531a4.
- All 14 root launchers, browser tests and requirements files: 0e1b0ebe5faad41f18f0b0b679f9e634c1001aaa.

Each manifest contains path, tab, Git blob SHA, newline; Git blob identifiers of the complete remote manifests matched independently computed local identifiers. Historical repository documentation and benchmark files were retained. No private databases, conversation history, caches, logs, credentials, downloaded executables, model weights, or nested installation archives were uploaded.

Existing local changes from Codex (including OpenCode/Gemini and Ornith runtime configuration) were conserved as supplied; no functionality was developed, activated or expanded in this publication. Previous RC2 test results remain historical, not rerun here. Live provider/fallback, Windows, operational continuity and security qualification remain open.

## Pending operator preference
The operator requested Codex limits visible ONLY in Settings; the current local RC2 still displays them in the Operational Center. The operator assigned the UI correction to Codex separately, so this snapshot deliberately retains the tested current appearance. Do not treat the dashboard placement as accepted. No merge to main, release approval or deployment. F12 remains open.
