# NZ366 — Project & conversation UX (candidate, not implementation)
Baseline: product f535ecdf9f92dab36965cf6942ca76a710a730e5.
Authority: [Roadmap rev2 §§4,6,7](https://github.com/IoanNatanael/nazera-missions/blob/abe06d1e2f8975846a5041483ae7cca8a7262c83/docs/NAZERA-ROADMAP-V1.md), blob c86a402155853dd87dd78dced9bbf1ed7f61e8b2.
Learning OFF / Restricted / Free-only. Independent candidate; no activation or freeze change.

## 1. Existing product and design continuity
- static/index.html (677f3671ea78c3db95b3eadc3329b4341b2cc483): paired shell, aside brand/nav/#missions, main header/#security-state/#emergency-stop, #compose/#form/#goal, #autonomous/#agent-form/#agent-detail.
- Existing detail: #agent-status, #agent-reason, #agent-usage, #agent-start, #agent-pause, #agent-evidence, #agent-events; reuse these renderers, not a second execution controller.
- static/style.css (4f49f43be749c3801486f209e316a6d5c1c54d93): lines 1–20 Graphite/Mint tokens, Segoe UI, 255px left rail and flexible main; 180 usage grid, 198/217 responsive rules. Preserve tokens, .seg, .quiet, .primary, .state, .muted.
- static/ui.js (aac93c29ea605c6ebf436d5a72554ab243f27d32): lockSession L6, api L16, refreshMissions/openMission/render L52–54, agentList L257, agentOpen L265, agentRender L298, cancelObservation/observeStop L385/392.
- Current UI is mission-oriented, not a verified multi-conversation project shell. Existing progress/budget is inline in agent detail, not an existing independent right sidebar.
- Historical continuity: DS-001 Rev1.1, Graphite & Mint, Dual Sidebar, Unified Adaptive Workspace, DS-CLE-001, Hidrofor seamless style. Original standalone designer docs not found in either pinned tree; these names are historical context, not reverified approvals. No CLE changes.
- Critique: replacing the mission shell or treating a mission as a chat would discard existing controls and confuse execution with conversation. Global mission lists cannot simply be hidden by CSS to establish isolation.
- Recommendation: extend existing vanilla HTML/CSS/JS shell with scoped navigation and a collapsible activity region, keep mission views and deterministic authority intact.

## 2. First slice (candidate)
Create/open/switch a project, create named independent conversations, reopen exact conversation, browse real project folder, view scoped chat and existing mission progress/budget.
No automatic model call, indexing, migration, file ingestion, transfer, or execution on navigation. New chat starts empty; sending a message must not silently launch a mission. Until Director chat contract exists, support local draft/history and explicit existing mission preparation only.
Project identity is stable opaque ID, not display name or path. Conversation identity belongs to exactly one project; mission association explicit and immutable for this slice. No shared global history fallback.
Existing legacy missions remain in a separate legacy view; no implicit assignment or migration. New project mode must not expose global lists or global memory results.
Proposed first slice excludes delete/move/rename of physical files, shared folders, cross-project search, memory/skills activation, provider changes and final visual polish.

## 3. Compact layout (desktop)
```
 NAZERA       Project A / Design review          Restricted | STOP
 ┌─────────────────┬───────────────────────────┬──────────────────┐
 │ Projects     +  │ Design review             │ Activity       ‹ │
 │ > Project A     │                           │ Mission / state  │
 │   Project B     │ Conversation history      │ Existing usage   │
 │ ─────────────── │                           │ Budget / limits  │
 │ Conversations + │ Results / linked mission  │ Progress/events  │
 │ > Design review │                           │ Evidence links   │
 │   Calculations  │                           │                  │
 │ ─────────────── │                           │                  │
 │ Files  Import   │                           │                  │
 │ > src/          │ [Draft / message input]   │                  │
 │   report.md     │ [Prepare mission]         │                  │
 └─────────────────┴───────────────────────────┴──────────────────┘
```
Left rail: project list, named conversations and lazy folder tree, subtle separators; actual path in expandable breadcrumb, not repeated in each row.
Center: active project/conversation identity always visible; chat history separate from execution events; preserve existing composer and explicit approval flow.
Right: reuse agent detail usage/status/event/evidence components in collapsible activity region; no duplicate budget calculation. Narrow screens collapse navigation/activity into accessible drawers; STOP remains visible.
Settings and global labs remain separate explicit destinations; never render them as project data.

## 4. Interaction and failure states
- Create: name + explicit local root selection/confirmation; show actual Windows path and whether existing/new folder; no overwrite or auto-import.
- Open: select registered project; if root missing, offline or denied show HOLD, no fallback to another folder. Rebinding requires separate explicit approved operation.
- Switch: clear prior content immediately, cancel stale reads, bind response to project+conversation+request generation; show loading then empty/content/error. No auto-resume or STOP on switch.
- Unsaved draft: explicit save/discard/cancel; drafts scoped to conversation. Running mission remains bound to original project; show global STOP and neutral busy indication without leaking other project contents.
- Empty: New conversation / Import file affordances; no invented history or sample client files.
- Error: actionable local reason, retry read only; uncertain mutation reconciled before retry. No automatic replay.
- Permission: pairing/authority unchanged; locked UI hides/inerts content; denied actions explain reason, never offer implicit grant escalation.
- STOP: reuse global emergency stop and existing observation; requested/confirmed/unknown distinct. Cooperative pause remains separately labeled; no claim of termination from UI click.
- Import: explicit source and destination, preview name/size/collision; drag/drop only selects, confirmation required. No overwrite, indexing, provider upload or grant creation.
- Export: explicit selected project/conversation/artifacts and destination, preview scope, exclude secrets/other projects; portable files + metadata manifest; no implicit transfer or backup of live SQLite.

## 5. Handoff interfaces (existing vs proposed)
Existing source anchors (line numbers at baseline):
- http_routes.py L11–40 allowlists, parse L53; app.py Handler L441, security/status L516, storage L537, missions L546/669. Existing /api/missions and /api/autonomous are not established project-scoped contracts.
- engine.py all_missions L91, public_mission L1171, public_missions L1521, read_public_artifact L1163; autonomous_engine.py list_missions L156. Architecture must bind ownership before projection, not filter in browser.
- storage_paths.py StoragePaths L37, session_paths L122, workspace_data L153; ARCHITECTURE.md L46–53 profile/SQLite/artifact layout. Preserve canonical profile, do not switch RSA_DATA or copy live DB.
- safe_artifacts.py _directory L387, open_source L449, read_snapshot L464, write_snapshot L487, list_files L562: evaluate reuse for scoped roots; do not assume arbitrary Windows folder safety. export_guard.py existing boundary to review before export.
- execution_authority.py scope L124, revoke_mission L447; retain existing grants, pairing, STOP and admission. semantic_memory.py add/search/delete L35/74/89 have scope parameter, but not proof of project authorization; no retrieval in first slice.
Proposed architecture contract (names illustrative, not existing routes): list/create/open projects; list/create/read conversations by project ID; list/read files by project ID and bounded relative path; scoped mission projection; explicit import/export preview+commit.
Server validates project/conversation/mission ownership and canonical root on every operation; no browser-supplied absolute path as authority. Windows drive/UNC policy, case-insensitive aliases, junctions/reparse points, traversal, reserved names, alternate streams, root replacement and TOCTOU require architecture/security decisions and negative tests. No new grants in this design.
Worker touchpoints after approval: static/index.html shell, static/style.css layout, static/ui.js scoped state/render; app.py/http_routes.py and storage/mission projection only after architecture contract. Reuse tests/test_operator_pairing_ui.js, test_stop_status_ui.js, test_nz262_revision_ui.js as regression anchors.

## 6. UX acceptance (future actual behavior, not executed)
- Create two projects with real distinct Windows roots and same-named chats; reopen exact independent history after restart; no provider call on navigation.
- Switch A→B while A read pending: no A text/file/mission appears in B, including errors, cached responses and export.
- Direct wrong-project IDs/path traversal/junction aliases denied server-side; UI reports HOLD, no global fallback.
- Missing/denied root, empty project, loading, stale response, failed save and uncertain STOP visibly distinct.
- Existing mission prepare/approval, usage, revision, pairing and STOP remain functional; no automatic replay or budget/grant expansion.
- Import/export require explicit confirmation; cancel leaves filesystem unchanged; collision never silently overwrites; export contains only selected project data.
- Keyboard: Tab logical order, visible focus, Enter/Space activate, tree arrows expand/navigate, Escape closes drawers and restores focus; aria-current/expanded/status, labels and non-color state cues.
- At desktop and narrow viewport, no clipped controls, horizontal page overflow or inaccessible STOP; test long Windows paths and names.
- Architecture/Designer critique before implementation; Security negative tests and coordinator acceptance before integration. Final polish only after functional evidence.

## 7. Evidence limits
Static source read only; no runtime/UI tests, PC/VM/GPU/model/provider calls, dependencies or CI requested. Prior standalone design originals unavailable at pinned trees; historical continuity used conservatively. All new interfaces and layout are candidates, not current capability or permission. No product implementation or activation.
