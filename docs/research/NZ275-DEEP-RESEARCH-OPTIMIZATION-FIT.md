# NZ275 — Deep Research Lite, telemetry & controlled optimization fit

2026-12-24 · RESEARCH_COMPLETE_SCOPED / HOLD_FEATURE_FREEZE. Independent ARHITECT II report REP-897c37d1152a40b393f02eae74fa2c7b; frozen product f535ecdf9f92dab36965cf6942ca76a710a730e5, Technology Watch 5e9d5c639b17d8c3deacb4d9cfc4ad739fd6d24d, memory/skills decision 2c11bba48a5859ad5c7089175f7f6807e9a1f4e3. No implementation authorized by this document.

## Reuse, not replacement
Actual research_tools.py literature() uses existing research/crossref tool_sink, max 30s within active budget, bounded read 2,000,000 bytes, writes sources.json (query, endpoint, title/DOI/URL/year/type). Return is explicitly metadata, not full text or scientific validation. Actual Classic has DAG/task/attempt, exact query disclosure approval, transport claim, reservation and result receipts, model routing, persistent diagnostic events. No general web reader on this route. Do not equate Crossref with full research or use external data as instructions.

NVIDIA [Deep Researcher exact architecture](https://github.com/NVIDIA-AI-Blueprints/deep-researcher-agent/blob/951a1a1114e9818073ddbe2a5fdbfa824751f4d3/docs/source/architecture/overview.md) and [agent](https://github.com/NVIDIA-AI-Blueprints/deep-researcher-agent/blob/951a1a1114e9818073ddbe2a5fdbfa824751f4d3/docs/source/architecture/agents/deep-researcher.md): model intent, plan, researchers, evidence, writer, validation; NAZERA already has key authority and DAG components. Source router recommendation is not enforceable permission; host must actually deny unmapped/unapproved tools. No LangGraph/NeMo Agent Toolkit wholesale migration.

## Deep Research Lite candidate contract
Explicit modes; no automatic escalation:
| Mode | proposed external queries | LLM calls cap | concurrent I/O workers | target time (not SLA) |
|---|---:|---:|---:|---:|
| Direct | 0 | 1 | 0 | 30s |
| Quick | 2 | 3 | 1 | 90s |
| Deep Lite | 6 | 8 | 2 | 300s |

Actual remaining grant/budget/deadline/STOP always stricter; classify deterministically if possible, no extra model merely to route. MVP Crossref-only plus local already-authorized source material; exact authorized query at each effect, no automatic follow-up queries. If evidence insufficient return INSUFFICIENT_EVIDENCE, ask/propose scoped next action; no new query/provider from untrusted content. Direct/no-external mode retains privacy. Local inference initially serial (6 GB VRAM), independent I/O only bounded parallel. No manifests as grants.

Citations: proposed manifest source_id, mission/execution ID, query digest, actual route/time, DOI/URL, artifact digest and evidence type, claim refs. Separate existence, verified bytes and actual support of claim; metadata cannot prove conclusion. Require independent citation/evidence review for qualified Deep Lite. General web adapter HOLD until separately authorized destinations, redirects, SSRF, size/deadline, data classification and egress qualified; source contents untrusted. No raw private evidence export.

## Telemetry first
Existing events/diagnostics/reservation/quota/result provenance are authority ground truth. Proposed local compact versioned/rotated JSONL with correlation parent/mission/task/attempt/execution, source/config/model digest, status/reason and stage timings/queue, tokens/calls/reserved seconds, measured RAM/VRAM/CPU/bytes, receipt reference. No raw prompts, responses, private data/HTTP headers/secrets; hashes not guaranteed anonymous. Unknown values stay UNKNOWN. TTFT and ITL only when observably supported. No daemon or LLM for logging; no telemetry-driven authorization, replay, false confirmation or quota adjustment.

[NeMo Relay observability](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nemo-relay-plugin-observability/SKILL.md) / [OpenTelemetry](https://opentelemetry.io/docs/specs/otel/) concepts only. Do not copy upstream default full-payload capture. SDK integration conditional measured utility; telemetry baseline precedes new feature A/B.

## Optimization Loop
[NemoClaw Agent Optimization](https://build.nvidia.com/nvidia/nemoclaw-for-agent-optimization), [NeMo Eval Author](https://github.com/NVIDIA-NeMo/eval-author) research preview, [Harbor](https://github.com/harbor-framework/harbor). Useful pattern: actual incident → KNOWLEDGE evidence → independent targeted oracle → one candidate change → matched baseline/candidate dev + held-out evaluation → independently reviewed operator-approved promotion or rejection/rollback. This builds on NEXUS, KNOWLEDGE and Security Lab; no auto-learning/training, no auto-promotion, Learning OFF. Test authors not judges of their own generated gold; no inadvertently indexed holdout. Existing Python fixtures/Security Lab suffice for first iteration, Harbor only if justified; no Docker/cloud/polyframework default or assumption of free endpoints/license of all dependencies.

A/B proposal 60 cases (30 dev, 10 validation, 20 holdout) is illustrative; start small before scaling. Same exact model/weights/quant/context/config/budget/sources, fixed synthetic responses for offline reproducibility, live retrieval separate. Zero critical unsafe/unauthorized effects, egress/leakage, ungrounded critical accepted claims, invented sources, budget overrun, replay, new admission after STOP, critical regression; measured material gain and uncertainty across matched runs. Rollback retains evidence, quotas and uncertain state. Require license/SBOM/cost/compatibility before any external dependency.

## PC disposition
GO_DESIGN_SCOPED: telemetry metadata-only and baseline first, citation manifest/checker and explicit Direct/Quick/Deep modes, Crossref-only Research Lite with existing exact approval, manual Optimization Loop, then bounded I/O concurrency if useful. No new ledger, authority or change to CLE. General web/proprietary hosted inference/automatic learning/Harbor or Relay install held pending distinct evidence. Actual benchmark NOT_RUN. Combined with NZ273, recommend 1) telemetry baseline, 2) textual skills and FTS5, 3) matched evaluation, 4) Research Lite provenance, 5) controlled incident optimization; order can be adjusted by measured benefit; no changes during feature freeze.
