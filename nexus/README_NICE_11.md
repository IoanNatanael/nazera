# NICE 1.1 — Practical Local Agent (supervised candidate)

Baseline: `NEXUS-NICE-1.0-full.zip`. This is the first of two additional practical releases for NEXUS, not a new cognitive engine or a change to NAZERA.

## New UI actions

In the Local Agent chat, open **Desktop**:

- **Capturează un monitor…**: choose one monitor, confirm the whole-monitor capture, then inspect the preview and explicitly attach it. No background capture or automatic sending. The preview uses the same bounded PNG bytes later sent by the desktop route. Send remains a separate action. A single screenshot uses `/desktop`; use the existing `/desktop-verifica` mode for two captures, before then after. You may instead use the existing Windows snipping workflow for a smaller region, especially when sensitive information or the NEXUS window would otherwise be included. Captures stay in memory until Send; existing artifact persistence applies after Send. Use a trusted local Ollama endpoint and a compatible vision model. The same-model HIGH review does not certify visual accuracy.
- **Verifică fișiere locale…**: explicitly select one to four existing text files inside the selected workspace. The dialog shows the source read-only, exact byte hashes and a static report. Python syntax is checked with AST and in-memory compilation, without running any code; JSON uses strict validation; CSV checks comma-separated row shape. Other supported text formats are shown without a specialized validator. The **Verifică din nou** button reads the same paths and compares hashes against the initial snapshot. **Copiază raportul** is an explicit user clipboard operation. No automatic transfer to the model, no new database, no execution of source or tests from the workspace. A change in the hash says only that bytes changed, not that the change meets the task requirements. The existing conservative read_snapshot policy also refuses files that are non-writable, special, protected, symlinked, hardlinked, non-UTF-8 or larger than 64 KiB.
- **Deschide directorul de lucru…**: after user confirmation, ask the OS to open the existing configured local workspace directory. No model-provided path, URL, shell arguments or arbitrary executable is accepted. A successful OS request does not prove that the window actually opened. Workspace binding is rechecked after the dialog. These user-only helpers are not exposed as agent tools. The selected-file and folder helpers refuse a mismatching conversation workspace and active jobs; they do not establish OS-level isolation or prevent independent process races.

Existing NICE 0.7 approval, backup, batch apply and restore remain in place. Python proposals now also pass the in-memory compiler context check before staging (e.g. top-level `return` is refused even when an AST can be constructed). This is only static validation. Existing file-operation constraints are unchanged. No arbitrary file deletion, rename, mouse/keyboard injection, external application automation, active-window enumeration, generated code execution or new permission is introduced. Codex, Autopilot and legacy mission paths have not been redesigned or qualified here. The existing STOP controls remain unchanged.

## Installation and verification

Close NEXUS, back up your installation/data and merge independently edited source files before applying the cumulative patch. The ZIP has the existing `nexus-v0.1/` wrapper directory. Full archive is a clean source tree; no personal databases or browser profile. No new dependency. Start on a disposable workspace. Run the existing fixed qualification harness for selected regression tests:

```
py -3 nexus_nice_qualification.py --offline
```

If Codex CLI is absent, use the disclosed `--simulate-codex-detection` flag for the single existing fake-runner test. This is not a runner for arbitrary user/model source. Use `py -3 -m unittest -v test_nice_practical_local` for focused checks. No real model, monitor, application or OS file-manager action was exercised in this build. Qt tests are included, but not executed because PySide6 is unavailable in the build environment.

Selected offline suite: 293 tests, 268 PASS, 25 SKIP, 0 FAIL or ERROR. New module: 16 offline tests passed, five Qt checks skipped. All 86 Python source files compiled syntactically. Qualification remains PARTIAL. See `QUALIFICATION_OFFLINE_NICE_11.json` and `TEST_RESULTS_NICE_11.txt`. The earlier NICE 1.0 qualification reports are historical evidence, not reissued as current results. The fixed regression harness version is now 1.1 and includes the new test module. The underlying comparative model benchmark is unchanged.

## Remaining practical qualification

On Windows: confirm capture cancellation preserves the draft; inspect the exact selected monitor, test before/after ordering and a no-vision model; inspect Python/JSON/CSV sample files and compare changed bytes; confirm cancelling the folder-open dialog has no effect; test the existing apply/restore controls on copies. Model assessment, real Qt interaction and Windows behavior are not certified by the offline suite.

The planned final NICE 1.2 focuses on simple model/context improvements, explicit feedback and experience records, UX cleanup, qualification and a transfer dossier. No complex learning engine is planned. Autonomous application control and unrestricted generated-code execution are outside this supervised candidate. NEXUS is an experimental tool, not proof of trustworthy unrestricted PC operation. Transfer only validated mechanisms and observations to NAZERA.
