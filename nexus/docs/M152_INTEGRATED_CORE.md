# M152 — Integrated Core and Lightweight Self-Maintenance — PARTIAL

Authorized base 15e577e5f14b541ccda5096c8439ccce47ba67e5 / c2eccf0d6e5ae2d157b115de3a90d3cf68d9515a. Code/fixture candidate 6f0be866d3e57abbf5d2f32758fc675e6c6bcb53, tree e633af06fceefe36e9c0469e82b769d351c06f17; this report is a documentation-only follow-up on candidate/f12-rc3-m152-integrated-core. M150/M151 preserved. M153 host files unchanged.

## Implementation and scope

- Existing M151 dispatch now records the canonical dispatch-job digest and binds saved result to it in existing SQLite settings. Recovery checks current mission/attempt/executor, mandate prompt hash, scope, prompt and stored job/result digests. Old M151 records without digest are admitted only with exact persisted job and mandate identity. Typed results use existing record_dispatch_result; UNCERTAIN remains uncertain, a closed/stopped attempt's late evidence is marked informational without restoring authority. A missing proof becomes a stable uncertainty note once. No new attempt, fallback or provider call in recovery.
- Controller and existing desktop supervision invoke a bounded, rotating scan (~60 seconds, four interrupted attempts per scan). Local saved evidence is read immediately; optional M153 lookup_saved_attempt(job,cancel) is feature-detected and must be read-only and bounded. No substitution of run_host. The M153 native/WSL reader is not in this pinned base; proposed exact interface communicated in issue #100 comment 7739447569. Full cross-branch qualification remains pending.
- Reuse CoordinatorDialogue.failure/live_issues, DIALOGUE_INCIDENT/events and dialogue_seen:err markers. Two repeated observations within 180 seconds of the same component/exception/source location/version yield one scoped maintenance request; source hash rather than a mutable display version is the fingerprint, no raw exception message/locals. Recent event evidence supports restart recurrence; a clear ends the live fault. External connection/heartbeat warnings are diagnostics, not software-change authority. Deterministic maintenance message asks Coordinator to issue an ordinary engineering mandate with exact base, candidate branch, reproduction, tests and report. No inference for incident consultation; no self-authorization, self-install or activation. STOP/PAUSE, quiet and ordinary result priority preserved. An unclicked parked maintenance report can retry once with same ID through existing restore_unsent_report; no ambiguous-send replay. Corrected lock acquisition order in the new code (store before dialogue guard).
- Added eight actual-store/controller integration tests (new M152 suite). NOT_RUN here. No existing test weakened or removed.

## Actual qualification evidence

1. Linux, Python 3.13.5: /tmp/m148, exact complete M148 directive module and test fixture. git hash-object verified both match integrated candidate. Command: cd /tmp/m148 && git hash-object nexus_operational_directives.py test_f12_rc3_m148_directive_core.py && python -m unittest -v test_f12_rc3_m148_directive_core. Ran 9 tests in 0.218s, OK, exit 0. Real SQLite fixture, not full OrchestratorStore.
2. V8 connector-runtime executed exact tracked browser JS/fixture sources with fixture DOM, Chrome, download/network, CommonJS/fs/vm/assert/test and URL/timer shims. Final results: recovery_0911 6, artifact_bridge 4, M150 recovery 5, coordinator_decision 6, DOM 2, rotation_tabs 4, rotation_manual_guard 9, chat_rotation 3 = 39 PASS. Initial rotation_tabs lacked structuredClone (4 harness failures); initial chat_rotation shim did not expose top-level projectTransfer declaration (3 harness failures); corrected only harness semantics and reran all affected fixtures, all PASS. No Node CLI exit or real Brave claimed. JS sources are unchanged from exact integrated base. 48 focused checks total, not new Python implementation or full-system qualification.
3. Full Python integration NOT_RUN: no complete byte-identical checkout is mounted. Prior /tmp/m150 contains only 11,344-byte orchestrator and 1,577-byte supervisor method extracts; deliberately did not rerun M150 extracts as a substitute. Library discovery identified recent nexus-v0.1 and NAZERA source ZIPs and RC2 patch; attempted raw materialization of three relevant archives, all rejected (no authorized raw-byte materialization path). One accessible transfer text was decoded and found to contain benchmark evidence, not source. GitHub connector can read exact full individual files; no shared filesystem channel for direct bulk transfer of private repository source to Python runtime, and no existing GitHub Actions archive (artifact count 0). Bulk dependency exploration exceeded connector-call limit. No repeated DNS attempt. Full dependency closure therefore not reconstructed; no import/test PASS claimed for changed Python or actual OrchestratorStore. No external storage, provider, CI dispatch, installation, live browser, paid services or NAZERA activation.

## Reproducible offline qualification on exact candidate checkout

Use a verified checkout of 6f0be866d3e57abbf5d2f32758fc675e6c6bcb53 (or its documentation-only successor with identical code blobs). First check git rev-parse HEAD and git ls-tree -r HEAD against the pinned tree, verify files with git hash-object. Use existing Python and Node, isolated fixture data/temp paths, network disabled except loopback; no real providers or live browser. No installation. From nexus/:

    python -m unittest -v test_f12_rc3_m146_authority test_f12_rc3_m148_directive_integration test_f12_rc3_m150_recovery_core test_m151_executor_integration test_f12_rc3_m152_integrated_core test_f12_rc3_continuity test_f12_rc3_fallback_order test_recovery_0911 test_artifact_transfer_reliability test_report_reconciliation test_dialogue test_chat_rotation
    node --test test_recovery_0911_browser.cjs test_artifact_bridge.cjs test_f12_rc3_m150_recovery_browser.cjs test_coordinator_decision_browser.cjs test_dom_0922_browser.cjs test_rotation_tabs.cjs test_rotation_manual_guard.cjs test_chat_rotation.cjs

The M150 recovery_core is explicitly method-fixture regression only; M152 adds full-store file recovery. Full Python suite may expose earlier contract/fixture defects; do not weaken assertions. Record per-test failures, actual exit and environment. Verify no real model/CLI invocation. Existing quality workflow triggers only main/feature/** or manual dispatch; no candidate push trigger. No verified CI budget/authority, so no CI dispatch proposed as completed.

### Exact principal source and fixture blob pins (not a complete dependency closure)

| Path | Git blob SHA-1 | Bytes |
|---|---|---:|
| nexus/nexus_orchestrator.py | 508c896d8c700c23163ce3e66729da4f03c9fad8 | 284979 |
| nexus/nexus_engineering.py | dad1b572b23b1a83c9de5587618ce2fe29fe6912 | 32701 |
| nexus/aml/coordination.py | f078228fa221610b73aa6e22ef310787dde2ed38 | 27787 |
| nexus/nexus_ui/backend.py | ae883b1bbf45549695ef376e4377a7cbfb403f38 | 179303 |
| nexus/nexus_opencode_host.py | 1c9981f019ba13c1af1cba3d966e5e1e352cdf9b | 29299 |
| nexus/nexus_opencode_project.py | b491aedb183081d433b602d842fc62ab382c9a32 | 17444 |
| nexus/nexus_continuity_supervisor.py | 9bbbba711c390002eb86031bc1d83493bb4749a5 | 23184 |
| nexus/nexus_operational_directives.py | 1f1cc46fa263a7a5f745520b56f4c20d222f92c6 | 8740 |
| nexus/browser_bridge/content.js | 62c0b17710ce754806aedc080d2ade8ce63cf839 | 101340 |
| nexus/browser_bridge/background.js | f48860f273cf5c09e76230558584615942cb38da | 14619 |
| nexus/test_f12_rc3_m152_integrated_core.py | ebd91b9b67d51be934c7ab56ed391933c2bf60b7 | 12554 |
| nexus/test_f12_rc3_m146_authority.py | 278ba9775ee8496f80528faf6b244057e4afe3f9 | 6869 |
| nexus/test_f12_rc3_m148_directive_core.py | 95b2b080274c1b503d3b9eac822c1758cb244b43 | 8784 |
| nexus/test_f12_rc3_m148_directive_integration.py | 3e2dbc8c046397d5c8159b4db5977cfb87ac036d | 7275 |
| nexus/test_f12_rc3_m150_recovery_core.py | 8dc7ff49cef7be28549c2e7a93d2838b952bae1a | 9532 |
| nexus/test_m151_executor_integration.py | f8a2e092cb4a57bb91093dd3d8df825cd858c747 | 5668 |
| nexus/test_f12_rc3_continuity.py | a4f96701f640d7fee8ca3a326eaa82d3815f9f24 | 9182 |
| nexus/test_f12_rc3_fallback_order.py | 7c11a80bcdd428592b92a0635967b4b69399eb20 | 9825 |
| nexus/test_recovery_0911.py | 3f56fe74044d9a84c829253f94dcd1dceaa0153c | 9236 |
| nexus/test_artifact_transfer_reliability.py | 7b6846505a740d823aaec38a0c1a44da0f23a1ef | 6111 |
| nexus/test_report_reconciliation.py | ba97088739fd8e2e20313b4543d5899d65b9edf4 | 12708 |
| nexus/test_dialogue.py | 208fddc19aba67ec81dd0b22df7f7b2676ce1e34 | 10466 |
| nexus/test_chat_rotation.py | 5c864c5d38d65272cd91c6486920a11c0d548fdf | 6559 |
| nexus/test_recovery_0911_browser.cjs | a72ace71f5ad9d675b61fc7b2264a9b3461446be | 3643 |
| nexus/test_artifact_bridge.cjs | cb3221585f19ef373a08ea7a640f2f471cd78ba6 | 5250 |
| nexus/test_f12_rc3_m150_recovery_browser.cjs | 4b21713d033b332eee5e6b8aa231b0ce58d5adb1 | 5411 |
| nexus/test_coordinator_decision_browser.cjs | bc400d636588fea0aa13d7358d71a6d7564e5c82 | 2210 |
| nexus/test_dom_0922_browser.cjs | 9bd7f6fa6614b54578606a64669ff32194c3e61e | 5067 |
| nexus/test_rotation_tabs.cjs | 7703b2f6b90549108947fd021b1c221c0fa420ac | 5364 |
| nexus/test_rotation_manual_guard.cjs | dbb118df232e808c1e94cb1b50de031a6fd60fbc | 4483 |
| nexus/test_chat_rotation.cjs | 017615708a6e59c68a3e2bd5857b0ced64bf1af5 | 3961 |

## Disposition

PARTIAL. Core recovery and maintenance candidate published. Native/WSL lookup, full-store restart/recovery, actual integrated routing cooldown->OpenCode->report, independent executor progress under held report/UNCERTAIN, archived/withdrawn replay, concurrency, STOP/PAUSE regressions and full offline qualification remain open. No new supervisor or registry. No activation/merge/release.
