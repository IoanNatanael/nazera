# v0.12.4 — Execution Safety & Infrastructure Hardening: implementation checkpoints

Status: WORK IN PROGRESS; not a qualified candidate. Baseline `93c0a1650f9490ac53f8aee7c09654010dacc39c` (main). Approved Architect II Revision 1.0, with Project Control's P0 clarifications.

## WP-00: inventory (static, baseline)
| Boundary | Entry points / downstream sinks | Existing limitation / target WP |
|---|---|---|
| Autonomous | autonomous_engine.begin_decision / begin_action / run_loop -> autonomous_tools.invoke / execute -> network, lab, engineering | planning checks alone are not dispatch authorization; WP-01/02/04 |
| Classic DAG | engine.make_plan, execute_task, cli_response, lab_task, start | legacy model/CLI, research, lab and data paths need same policy or disable; WP-02 |
| Native | engineering_execution.run -> engineering_runtime.Runner.call -> engineering_models.run | discovery is not approval; native not sandboxed; child cleanup best effort; WP-03/04 |
| Docker | python_lab.run / diagnostic / stage_inputs / bounded_run, engineering_models diffusion_1d | immutable image approval, local daemon, cleanup verification and evaluator authority; WP-05 |
| Local HTTP | app.Handler.do_GET / do_POST; static/ui.js downloads | sensitive GETs not token-gated; direct ecosystem, benchmark, provider, data, lab and mission endpoints; WP-02/06/08 |
| Credentials/network | gemini_api, external_providers, quotas, engine.ollama, specialist_tools, research_tools, data_engine, semantic_memory, intelligence_lab, tool_ecosystem | inventory actual calls and reservations; no new model privileges; WP-02/06 |
| Evidence | evidence_integrity, experience_journal, autonomous_tools.verify_file, engineering_execution.publish | preserve IDs, revisions, metadata_only and cursor; verify exact consumed bytes; no evaluator authority from candidate; WP-05/06/07 |
| Persistence | studio.sqlite, quota.sqlite, providers/intelligence/semantic databases | additive schema only; unknown outcomes never replay automatically; WP-01/04/06 |
| CI | ci_check.py, .github/workflows/quality.yml | offline regression is not OS/runtime qualification; WP-07/09 |

## Preservation
Observed open PRs: #10 and #11 (Dependabot only). No v0.13.0 PR or distinct Learning Core branch was visible.
Preserve existing refs: learning-readiness f2d30f40, experience-journal d0536deb, evidence-integrity 06ee0139, autonomous-agent-engine 22a97363, engineering-execution-engine ca0ef819, nazera-rebranding 31fbac68. Independent Core Iteration 2 is reported as an archive, not verified or imported by this work.
No direct NAZIR communication channel available in this session. Project Control/NAZIR must preserve independent work; this branch will not write to other refs or alter ExperienceReader/Shared Experience Contract 1.0.
No access to persistent user profile; no real inference; no rebranding; no merge or tag.

## Qualification
See [provisional requirement and test matrix](infrastructure-compliance-v0.12.4.md). No requirement is fully closed. HARD-07/ST-40 for lesson promotion, ST-39, ST-41 and ST-44 are P0. ST-33 explicitly pending actual v0.13.0 end-to-end integration. Mock tests do not qualify OS isolation.
Direct GitHub connector cannot execute pre-push Gitleaks. Only synthetic authored source/docs may be committed here, with review and repository CI Gitleaks required before qualification; pre-push CLI scan not performed.

## WP-01 checkpoint
Standalone control ledger and nine contract tests: `4e5073bf`. Windows test handle fix: `7c9805272e164f14cb57c8eeff333efb0f435ffe`. [Verified CI](https://github.com/IoanNatanael/nazera/actions/runs/47136016985) passed 5/5 jobs. The ledger is not wired to existing production dispatch; WP-02 remains open. Persistent stop requests do not prove process interruption. No runtime qualification, independent audit, or release approval.

## WP-02a — transactional host foundation
The standalone ledger is retained for isolated tests. For production integration use additive tables in the existing operational SQLite database and join the existing transaction: grant, activity ownership, and checkpoint may then commit or roll back together. No change to ExperienceReader projection, cursor, evidence IDs or journal schema. No use of ATTACH across different DB files. The activity slot is an exclusive trusted-host primitive for autonomous/classic and future SHADOW; no Learning code is integrated, activated or given authority. Mission time is a wall-clock deadline, not the sum of sequential maximum operation timeouts. Future Learning must use the same authority and an explicit budget delegation/accounting contract, not duplicate provider charges. Further integration and actual effect/launch checks remain required.

## WP-02 through WP-09: intermediate implementation checkpoint

Code checkpoint `f29f4ab000e2cca8ee980877cd875d99f05cd275`: [GitHub CI run 47429309121](https://github.com/IoanNatanael/nazera/actions/runs/47429309121), 5/5 jobs green (Windows Python 3.12/3.14, Linux Python 3.12, Gitleaks, Quality Gate). Windows 3.12 log records 253 tests, OK. Not a qualified release candidate.

- WP-02: autonomous and classic engine dispatch and selected model, research, auxiliary and engineering adapters use common execution authority and a shared exclusive activity slot. Native Codex/Claude CLI routes disabled. Remaining alternate-path inventory and network launch/revocation race review required.
- WP-03/04: explicit native executable approval (canonical path, executable digest, version, template); Windows Job Object process-tree containment primitive tested with actual synthetic child processes on Windows CI. No blanket OS isolation claim. Unsupported POSIX native solver and OpenFOAM paths are disabled. Persistent emergency-stop latch, revocation and stop/status HTTP controls; actual external request cancellation cannot be assumed. No automatic replay of uncertain execution. Complete runtime lifecycle and provider-quota crash reconciliation remain open.
- WP-05: authorized Python Lab invocation, explicit immutable NAZERA_LAB_IMAGE_ID, local daemon restriction, lifecycle receipt and container absence checks; volume cleanup and daemon race qualification open. Candidate-authored tests are not authoritative evaluation. Existing trusted-host comparison remains outside candidate runtime; actual isolation and tamper probes still required. Lesson promotion not enabled.
- WP-06: authenticated sensitive GETs and downloads, known-secret HTTP export guard (reject entire output rather than modify artifact bytes), serialized operator configuration mutations through 14 HTTP routes. Unknown/encoded secrets beyond recognized forms, non-HTTP exports, persistent-profile migration and all internal/CLI mutation paths not qualified.
- WP-07/08: synthetic regression tests, Windows process-tree probe, HTTP export guard, emergency latch and operator-exclusion tests; operator status/stop/revoke API and UI control. No full ST-01–44 audit or mutation-test qualification. WP-09 is checkpoint documentation only.

## Learning compatibility constraints (Project Control)

Compared contents of experience_journal.py, evidence_integrity.py and docs/experience-evidence.md to baseline 93c0a165: all identical. No ExperienceReader projection fields changed. Global authority is the intended future parent of Learning budgets; delegation and exact single accounting still need integration evidence. Exclusive activity primitive can support SHADOW, but no SHADOW scheduler or Learning Engine was integrated. Candidate code has no new promotion authority. Operator configuration is excluded during active execution at guarded HTTP entry points; full routing-write inventory remains open. ST-33 is deferred to actual v0.13.0 end-to-end integration. No independent audit, real provider requests, user-profile access, or Codex runtime qualification performed. No merge, release, version bump, rebrand or Learning integration.

## Resume checkpoint — restricted audit handoff

Code checkpoint `6ce9db00b39593196a54a5dc92abb036aa6e1569` passed [CI run 47437930194](https://github.com/IoanNatanael/nazera/actions/runs/47437930194) on all five jobs. Subsequent code checkpoint `49725ce3631786c5079c3ee395758d7e0c72a260` is the proposed audit target; its CI must be checked separately.

- WP-02/04: `e3e3acd`, `234b46f` — durable quota receipt, unique provider ledger linkage, effect identity, first-send and subsequent write fence; no automatic retry after uncertain dispatch.
- WP-06: `6fccc46`, `74ce169` — exact known-secret guard for text exports, opaque format withholding, exact descriptor snapshots for data and lab inputs.
- WP-03/04/06/07: `2f48420`, `83a6caf`, `eb7f03a` — fixed command contract, executable approval fields, bounded HTTP admission, Windows overload regression fix and positive download test. Ctrl+C persists stop.
- WP-05/07: `6ce9db0` — production lab fail closed regardless of configured image; fixed synthetic Docker probe; actual Gemini adapter with mock timeout checks persistent single reservation.
- WP-06/08: `49725ce` — trusted configuration fence, CLI and UI handling, synthetic restore regression. Check its CI separately.
- WP-09: [matrix](infrastructure-compliance-v0.12.4.md), [local qualification runbook](hardening-local-qualification.md). No Learning changes or promotion authorization; audit target only.


## Corrective implementation handoff — 2026-12-05

Code target `97103b5702f2203b635df2f0ce51d20e40705be1` — [CI PR 47448701713](https://github.com/IoanNatanael/nazera/actions/runs/47448701713); All five PR jobs verified PASS on this exact code SHA. The documentation-only descendant is not a new code target.

The prior code checkpoint `7239aaae0ba464f5cb0f057711d33bc35e410825` passed both push/PR CI (47447894090, 47447900047); 292 tests on both Windows configurations, 287 passed + 5 skipped on Ubuntu, autonomous selftest 8/8. Corrective commits after the original audit: 69dc0c2, 945aedb, cdf9771, ee3e502, 63d7eb4, a2ef60b, 1f827da, a85b496, c34df27, 7239aaa, b7874a8 and 97103b5. Intermediate CI failures were conservatively retained, including the old lab fixture expecting paths instead of bytes and the old over-limit log fixture expecting a truncated file instead of withholding. No force push.

See the [AUD-I-01–10 and ST-01–44 matrix](infrastructure-compliance-v0.12.4.md) and [isolated CMD runbook](hardening-local-qualification.md). NO-GO for merge, release, integral runtime qualification and Learning integration. Restricted re-audit only. Python Lab production, OpenFOAM, POSIX native, Codex/Claude CLI, opaque binary exports and lesson promotion remain blocked. Core Iteration 3 remains separate. No personal profile or actual inference accessed.
