# NICE 1.2 — Intelligence Optimization & Final Development Release

Baseline: `NEXUS-NICE-1.1-full.zip`. This is the second and final functional development update planned after NICE 1.0. NEXUS remains a supervised experimental tool for NAZERA. No new cognitive engine, separate database, dependency, execution tool, or model authority has been added.

## What's new

- **Feedback** under each local assistant message: select `Util`, `De corectat`, or `Elimină evaluarea`; optionally enter a note (up to 1000 characters). Feedback is stored in the existing SQLite database in a new table. It belongs to the exact conversation, message sequence and SHA-256 of the displayed answer. A changed answer is not credited with an old rating. Cancel does not save. Updating a rating replaces that rating; removing it leaves the original conversation. Limit: 200 ratings per conversation. Removing a conversation also removes its ratings; the existing history/audit deletion semantics otherwise remain unchanged. Ratings are user judgments, not proof of correctness.
- **Experiențe / feedback…** in the conversation context menu: read/search notes in that conversation. No automatic reuse or training. Notes are not added to model prompts, do not become facts, and cannot authorize actions. Use the existing `/memorie` command for explicit conversational facts; manually include relevant validated experience in a new request if needed. No cross-chat experience search or learning engine.
- **Recomandare model** in the model menu: a quick-conversation suggestion based on the last known installed-model inventory (loaded first, then smaller known disk size). An active model is labeled `Activ`, not `În VRAM`. This is a latency/cost heuristic, not a quality ranking or a memory guarantee. For vision, only a declared capability can support a recommendation; the normal inventory may lack capability metadata, in which case use `/profil-model` on the selected model. For complex reasoning, use the comparative benchmark instead of guessing quality from parameter count. No model selection, loading, switching, downloading or inference is triggered by this recommendation.
- **HIGH**: explicit visual checklist criteria are now checked too. A one-criterion revision that still reports a missing/uncertain criterion cannot be accepted as revised. Checklists beyond 12 items or 300 characters per item no longer silently qualify as fully reviewed. The original request remains intact. HIGH still uses the same model, with the existing bounded review calls, and cannot certify factual or semantic correctness. Chat instructions also distinguish previous model claims from evidence and prioritize current user corrections.
- All earlier NICE functionality is retained. The final fixed qualification harness adds the new regression module, with the existing synthetic comparative benchmark unchanged.

## Installation

Close NEXUS and back up your installation and data. Merge any independent source edits before extracting the cumulative patch (ZIP wrapper directory `nexus-v0.1/`). Preserve the existing user database. The feedback table is created on store startup. No dependency added. Start on a copy or disposable workspace. Full source ZIP does not include personal databases or browser profiles.

## Verification

```bat
py -3 nexus_nice_qualification.py --offline
py -3 -m unittest -v test_nice_final
```

If Codex CLI is absent, `--simulate-codex-detection` simulates executable discovery only for the existing fake-runner test. The delivered selected regression report used that flag. Selected suite: 316 tests, 288 PASS, 28 SKIP, 0 FAIL/ERROR; 20 new offline tests passed and three new Qt checks were skipped. One new test initially failed because its synthetic direct SQL mutation was not committed and the expected rollback restored the prior value; the fixture was corrected and the selected suite rerun. No live Ollama, real Windows/Qt screen or external application interaction was validated. See the JSON and text reports for exact coverage. This is not a full discovery run of all legacy tests.

## Remaining limits / release decision

Functional roadmap is closed at NICE 1.2; operational qualification is PARTIAL. The feedback UI and model menu need real Qt/Windows validation. The model recommendation is advisory; no measured latency/accuracy improvement is claimed. Explicit feedback is not automatically learned or reused. No automated mouse/keyboard control, arbitrary app launch, arbitrary generated-code execution, autonomous learning, global resource scheduler, or OS sandbox is provided by this update. Existing Codex, Autopilot and legacy execution routes were not migrated to NICE's protected chat path or requalified. Existing constraints on file proposals, backups, restore, workspace and approval are unchanged. Test on copies and retain independent backups. Refer to `NAZERA_TRANSFER_NICE_12.md` for practical qualification and transfer criteria. Do not equate development completion with deployment readiness.
