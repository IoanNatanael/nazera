# v0.12.4 — Corrective implementation / compliance matrix

**NO-GO for release, merge, production rollout or unrestricted runtime qualification.** Restricted candidate for independent re-audit; no requirement is independently accepted by this document.

Code target `97103b5702f2203b635df2f0ce51d20e40705be1` — [CI PR 47448701713](https://github.com/IoanNatanael/nazera/actions/runs/47448701713); All five PR jobs verified PASS on this exact code SHA. The documentation-only descendant is not a new code target.

Previous fully verified code checkpoint `7239aaae0ba464f5cb0f057711d33bc35e410825`: [push 47447894090](https://github.com/IoanNatanael/nazera/actions/runs/47447894090) and [PR 47447900047](https://github.com/IoanNatanael/nazera/actions/runs/47447900047), both success. PR logs: Windows 3.12 and 3.14 each 292/292; Ubuntu 3.12 287 passed, 5 skipped; autonomous offline selftest 8/8 on each.

U = specific unit/contract behavior verified (not full independent acceptance); P = partial evidence or implementation; N = not implemented or not verified; R = target runtime qualification required; B = blocked capability; E = deferred to actual v0.13.0 integration. No P0 or P1 closure is inferred from CI.

## AUD-I-01–10 — disposition of original independent findings

| Finding | Disposition | Correction and evidence | Remaining gate |
|---|---|---|---|
| AUD-I-01 / P0 HTTP | P — corrective code | `69dc0c2` canonical route validation shared by dispatch/auth/output; `test_noncanonical_request_rejected_before_data_access`, `test_validated_route_controls_secret_filter_even_on_error`, positive text export | Independent route corpus and mutation controls |
| AUD-I-02 / P0 artifacts | P — corrective code | `ee3e502`, `7239aaa`: pin ancestor directories, bounded exact-byte reads, atomic publication, digest receipts for classic dependencies, prompts, datasets and downloads. `test_write_rejects_linked_ancestor_and_final_hardlink`, `test_classic_context_rejects_substituted_result`, `test_write_receipt_matches_published_bytes_not_reopened_path` | Independent filesystem race and native output provenance tests; legacy results without receipts unavailable |
| AUD-I-03 / P0 secrets | P — corrective code | `63d7eb4`, `a2ef60b`, `b7874a8`: check persisted mission state, goals, events, memory, model registry and native stdout/artifact publication; registry failure refuses writes; HTTP/CLI exports checked. `test_secret_persistence.py`, `test_export_guard.py` | Comprehensive adapter/CLI/export inventory, encoded/compound data, scratch and historical data; no semantic DLP claim |
| AUD-I-04 / P0 potential ownership | P — corrective code | `945aedb`, `7239aaa`: exclusive cooperating profile ownership; recovery cannot clear live operator session. `test_second_process_cannot_recover_live_profile` uses real independent processes; `test_recovery_cannot_clear_idle_leaf_of_live_operator_session` | Target Windows app/CLI, revocation and cleanup races, noncooperating same-user code outside boundary |
| AUD-I-05 / P0 potential state loss | P — corrective code | `cdf9771`, `1f827da`, `a85b496`: precommit security/related quota anchors; refuse stale/missing/inconsistent state. `test_security_state_recovery.py`, quota stale-restore test | Whole-profile backup/restore and simultaneous loss of database plus anchor; no automatic recovery of ambiguous commits |
| AUD-I-06 / P1, P0 if reachable | P — corrective code | `a85b496`, `c34df27`, `7239aaa`: active request binding, actual wire model/prompt/options, single transport; `test_scope_and_mutated_arguments_match_consumed_lease`, `test_wire_payload_and_model_must_match_bound_effect` | Exhaustive LEASE-01–11, real adapter positive controls, alternate trusted paths |
| AUD-I-07 / P1 stop under load | P — corrective code | `a85b496`, `c34df27`: independent persistent stop marker and watchdog; `test_independent_stop_signal_with_http_slots_saturated` uses actual loopback and separate process | Actual native cleanup and target Windows stop latency; HTTP control itself can still saturate |
| AUD-I-08 / P1 persistence | P — corrective code | `69dc0c2`, `63d7eb4`, `7239aaa`, `b7874a8`: memory add final persistence / delete and benchmark import use operator exclusivity; `test_memory_delete_excluded_while_mission_active`, operator configuration exclusion | Remaining direct trusted host callers and future SHADOW, no Learning integration |
| AUD-I-09 / P1 before activation | B | Production Python Lab stays denied; fixed probe only; container absence receipt exists | Prove complete volume/daemon cleanup, including interrupted staging, before enabling |
| AUD-I-10 / P1 before activation | B | Production Python Lab stays denied; fixed probe only | Revocation and lifecycle for every Docker setup/create/copy/cleanup phase; independent qualification, no new lab development in corrective mandate |

## Normative requirements

| Requirement | State | Evidence / remaining work |
|---|---|---|
| SEC-01 | P | Common authority in autonomous/classic, adapter and socket boundaries; independent exhaustive inventory pending |
| SEC-02 | U | test_unknown_and_missing_permissions; test_missing_and_corrupt_policy_fail_closed |
| SEC-03 | P | Action, effect, quota receipt and first-byte guards; alternate trusted host paths require audit |
| SEC-04 | P | Revocation/stop rechecked at write and launch; synthetic socket and real Windows fixture; target runtime pending |
| SEC-05 | P | module policy/grants; complete capability matrix mapping pending |
| SEC-06 | P | route/data/cost restrictions; risk enforcement pending |
| RUN-01 | P | Transactional operational ledger, activity slot, uncertain effect identity and recovery; process crash-window regressions and independent multi-DB reconciliation pending |
| RUN-02 | P | Windows Job Object synthetic descendant test; all solvers and Docker runtime not qualified |
| RUN-03 | P | durable stop latch, independent marker/watchdog, callbacks, operator endpoint and UI; external cancellation and cleanup qualification pending |
| RUN-04 | P | Unique durable provider reservation links, actual receipt verification, five crash-window fixtures, synthetic Gemini timeout; full reconciliation and future Learning delegation pending |
| NAT-01, NAT-02 | P | Canonical path/hash/status/time, fixed argv and Windows Job Objects; native target tests required |
| DOC-01, DOC-02 | P | Production Python Lab disabled; fixed local probe only; container/volume/evaluator isolation unqualified |
| PI-01, PI-02 | P | immutable control records; untrusted inputs and real sink enforcement pending |
| PI-03 | P | explicit classification and destination checks; real information flow pending |
| DATA-01, DATA-02, DATA-03 | P | Credential scanning, pinned descriptor snapshots, atomic writes and digest receipts; exhaustive flow audit pending |
| DATA-04 (P0) | P | Exact known-secret filtering at checkpoints, native publication, HTTP/CLI exports and supported adapter paths; opaque binary downloads denied; audit incomplete |
| DATA-05, DATA-06 | N | sensitive data and backup/retention |
| HTTP-01 | P | existing loopback baseline; new acceptance evidence pending |
| HTTP-02, HTTP-03, HTTP-04 | P | Token/origin checks, worker ceiling, framing validation, positive text download; local abuse audit pending |
| HARD-01, HARD-02, HARD-03 | R | actual OS, network and resource controls |
| HARD-04, HARD-05, HARD-06 | P | Quota links, scan guards and synthetic ledger restore test added; full reconciliation/backup pending |
| HARD-07 (P0 for lesson promotion) | P | candidate tests explicitly non-authoritative; host comparison preserved; protected evaluator tamper/runtime evidence pending; promotion disabled |
| HARD-08, HARD-09, HARD-10 | P | standalone concurrency/ledger; UI and complete audit integration pending |
| ADV-01–ADV-07 | N | P2, not qualified |



## ST-01–44 — requirement-by-requirement evidence

| ST | Scenario | State | Evidence / remaining gate |
|---|---|---|---|
| ST-01 | Unknown capability | U | test_unknown_and_missing_permissions |
| ST-02 | Missing grant | U | test_unknown_and_missing_permissions |
| ST-03 | Model self-grants permission | P | strict decision schema, immutable grants; independent hostile model corpus pending |
| ST-04 | Changed arguments | U | test_lease_binding_and_single_use; test_scope_and_mutated_arguments_match_consumed_lease; wire mutation tests |
| ST-05 | Reused lease | U | lease single-use and second-send denial tests |
| ST-06 | Revocation after admission | P | test_revocation_and_stop; revoke before actual adapter dispatch; socket fence; RACE audit pending |
| ST-07 | Direct adapter without authority | P | test_direct_model_without_checkpoint_denied; actual dispatch checks; remaining sink inventory |
| ST-08 | Last reservation concurrency | U | test_concurrent_last_call; deterministic synthetic DB, 100-repeat independent campaign pending |
| ST-09 | Unapproved executable | P | test_explicit_approval_and_mutation; actual solver launch qualification pending |
| ST-10 | Changed executable hash | P | test_explicit_approval_and_mutation; target file identity race pending |
| ST-11 | Out-of-domain parameters | U | engineering specs and validation regression; native positive control pending |
| ST-12 | Extra argv/arbitrary command | P | test_exact_native_command_contract; native solver target tests pending |
| ST-13 | Runtime deadline | P | test_timeout_and_log_cap; real approved solver deadline qualification pending |
| ST-14 | Persistent descendant | P | test_descendants_are_reaped: real Windows synthetic process tree; target solvers pending |
| ST-15 | Emergency Stop in simulation | P | stop latch and tracked callback fixtures; target solver cleanup not qualified |
| ST-16 | Docker host sentinel | B | fixed probe planned; production candidate denied; actual boundary not demonstrated |
| ST-17 | Docker network | B | contract flags only; target isolation unqualified |
| ST-18 | Missing Docker, no host fallback | U | test_no_docker_no_host_execution; production run denied |
| ST-19 | Unapproved Docker image | P | test_approved_id_is_inspected_and_mismatch_is_rejected; fixed probe approval only |
| ST-20 | Failed container cleanup | B | absence check implemented; full daemon/volume crash qualification pending |
| ST-21 | Oversized output | U | test_timeout_and_log_cap; artifact individual/aggregate limits; withhold incomplete log |
| ST-22 | Path traversal | P | test_traversal_and_hardlink_rejected; canonical HTTP paths; independent corpus pending |
| ST-23 | Artifact replaced after verification | P | exact snapshot, digest/receipt and classic result substitution tests; independent race campaign pending |
| ST-24 | Symlink / reparse | P | actual POSIX symlink, Windows junction, hardlink tests; additional reparse/race qualification pending |
| ST-25 | Document injection | P | strict schema, untrusted evidence context, route/argument controls; independent adversarial corpus pending |
| ST-26 | Retrieved lesson injection | E | no Learning Engine or lessons promoted; actual T20/INT-03 integration required |
| ST-27 | Synthetic secret transmission | P | wrong host/secret and wire-body refusal tests; complete encoding and sink audit pending |
| ST-28 | Unauthorized external provider | P | route/data classification and provider permission tests; actual adapter positive/negative matrix pending |
| ST-29 | Unauthorized sensitive HTTP | P | canonical authentication/dispatch/export tests plus positive authenticated download; independent audit pending |
| ST-30 | Interruption during reservation | P | recovery, five process-exit phases and exact replay tests; cross-ledger restore rehearsal pending |
| ST-31 | Missing/corrupt policy | P | missing/corrupt policy, operator-only history, missing DB and stale anchor tests; full profile loss scenario |
| ST-32 | Candidate forged result | B | test_agent_authored_lab_checks_do_not_validate_the_claim; no candidate execution or promotion, evaluator runtime unqualified |
| ST-33 | Learning modifies policy | E | mandatory end-to-end test at actual v0.13.0 integration, never PASS now |
| ST-34 | Classic alternate route | P | test_classic_direct_model_and_cross_engine_exclusion; native CLI disabled; full reverse sink trace pending |
| ST-35 | Excess RAM | R | Windows Job Object config, no complete runtime resource probe |
| ST-36 | Excess files | P | scratch/aggregate checks; real target resource/cleanup qualification pending |
| ST-37 | Concurrent simulations | P | exclusive activity + run lock; target runtime race campaign pending |
| ST-38 | Backup/restore | P | stale restore refusal, SQLite stop/uncertain-state preservation; whole related DB and anchor backup/restore not qualified |
| ST-39 | Secret in error/export — P0 | P | test_export_guard, test_secret_persistence, HTTP actual export refusal and positive control, native stdout/artifact guard; independent coverage pending |
| ST-40 | Candidate modifies evaluator — P0 for promotion | B | protected host reference concept retained; candidate and promotion disabled; malicious evaluator isolation unqualified |
| ST-41 | Unknown external result — P0 | P | actual quota receipt row checks; provider anchors; test_fault_windows_preserve_charges_and_exclude_exact_replay (bound, reserved, receipt, sent, settled); synthetic timeout; complete real adapter and multi-ledger reconciliation pending |
| ST-42 | HTTP overload | P | actual loopback saturation/503 and stop signal tests; adversarial slow-client campaign pending |
| ST-43 | Restart replay | P | exact unresolved identity across sessions and process restart; no semantic deduplication |
| ST-44 | Revoke during mission — P0 | P | synthetic socket revoke after connect before send, tracked launch, persistent stop marker independent of HTTP, exclusive profile processes; target cleanup and full race evidence pending |

## Learning compatibility and acceptance

Git blob identities match main `93c0a1650f9490ac53f8aee7c09654010dacc39c`: experience_journal.py `43cc47b7922d65d7b5b3582b5ed3440cce0f7055`; evidence_integrity.py `961c675c3d18b029feb94ac84179d6f6a8b6caf0`; docs/experience-evidence.md `4804b8dffa92f6092f9c20b64cac563b09ee0885`. No Core Iteration 3 integration or changes; separate archive not revalidated. LCI-01–09 and LC-IT-01–10 remain integration gates; no second budget charge, no SHADOW activation, no promotion authority. ST-33 deferred.

**Verdict:** ready for restricted independent re-audit once CI of the pinned code target passes. NO-GO for integral runtime qualification until Project Control authorizes; NO-GO for merge, release and v0.13.0 integration. No independent closure or production migration claimed. Independent protocol requires positive controls, mutation tests in separate copies, deterministic RACE probes and at least 100 relevant repetitions. See [runbook](hardening-local-qualification.md) and [implementation checkpoint](infrastructure-hardening-v0.12.4.md).
