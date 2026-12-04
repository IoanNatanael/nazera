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
