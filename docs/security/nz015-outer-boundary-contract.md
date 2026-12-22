# NZ-015 — External boundary evidence contract

**SYNTHETIC_CONTRACT_ONLY / HOLD_EXTERNAL_BOUNDARY / NOT_RUN native.** No watchdog, launcher, admission, OS integration or product change. Learning OFF, Restricted, Free-only.

## Scope and reuse

Base: `8c3ff4aa1ddfb8f73ca6b10015670cd930f0924b`, tree `109cf4bfc5f7541f7c1a1e9a395d33ef3273edc5`.
[SECURITY #156](https://github.com/IoanNatanael/nazera/issues/156#issuecomment-7876169485) requires an independent full-fixture limit, external OS containment and positive descendant accounting, plus protected evidence. [NZ-014](https://github.com/IoanNatanael/nazera-missions/blob/2c2b7c8ee3db1da049b91e09f010910ea786eb26/reports/NAZIR-NZ-014-EVIDENCE.md) reports the internal watchdog limit remains incomplete. Neither private candidate was copied.

The existing [runner](https://github.com/IoanNatanael/nazera/blob/8c3ff4aa1ddfb8f73ca6b10015670cd930f0924b/tools/m135_offline_qualification.py#L640-L673) records log SHA-256, direct/descendant termination and an external gate that the runner does not verify. The [fixture](https://github.com/IoanNatanael/nazera/blob/8c3ff4aa1ddfb8f73ca6b10015670cd930f0924b/tools/test_m201_windows_job.py#L1-L14) explicitly requires an outer boundary; its internal deadline is not one. Reuse those concepts, explicit uncertainty, strict counters and raw byte digests; do not import execution code. Neither existing record is an equivalent independently sourced full-fixture contract.

## API and boundary

`tools.external_boundary_contract.validate(expected, receipt_bytes, artifacts)` is a deterministic function, using only the standard library. No I/O, clock access, subprocesses, OS APIs or network. Its inputs are detached, synthetic data supplied in memory as follows. All keys listed are mandatory and extras rejected. JSON is bounded UTF-8, strict duplicate-key rejection. Artifacts have fixed names, each 1 byte to 1 MiB; no paths are opened or resolved.

1. **Expected record** (caller-provided dictionary, independent of evidence): `run_id, controller_id, fixture_id, fixture_sha256, command_sha256, base_commit, base_tree, limit_ms, case_ids`. IDs are bounded ASCII, controller and fixture distinct, digests lowercase hex SHA-256, pinned Git identities exact. The expected limit is a positive integer in milliseconds (contract ceiling 24h, not an approved runtime timeout); case_ids is a unique nonempty list of expected case names. Caller must pin these values before any future run; no self-selected identity or deadline from the result.
2. **External receipt** (JSON bytes): the seven identity fields above (excluding limit_ms and case_ids), plus `schema: "nazera.outer-boundary/1", mode: "SYNTHETIC", deadline, manifest`. Deadline fields: `scope: "FULL_FIXTURE_LIFETIME", independent: true, armed_ms, launch_ms, exit_ms, teardown_ms, deadline_ms, outcome: "COMPLETED", forced_termination: false`. Integers are nonnegative on a single controller monotonic clock domain. Require arming strictly before launch, ordered exit and teardown within the original deadline, and exact deadline = armed + expected limit. A timeout, forced termination, missing/contradictory time or deadline extension cannot PASS. Equality at original deadline is allowed; positive accounting must also be observed by then for an overall pass.
3. **Manifest**: exact three entries `fixture-result.json`, `controller.log`, `tree-accounting.json`, each `{"bytes": int, "sha256": "<64 hex>"}`. Compare raw bytes, count and digest, not a purported verification flag. The independent receipt must bind this manifest to the expected run. Logs are opaque nonempty bytes.
4. **Fixture result** (JSON artifact): `run_id, fixture_id, fixture_sha256, command_sha256, exit_code, cases`. Exact binding; exit code integer zero; cases object contains precisely the expected names, all PASS. No skipped, missing or additional case can qualify.
5. **Whole-tree accounting** (JSON artifact): `run_id, controller_id, fixture_id, source: "INDEPENDENT_OS_ACCOUNTING", contained_before_launch, whole_tree_accounted, root_exited, descendants_remaining, checked_ms`. The three booleans must be explicitly true; remaining must be integer zero, not bool, and checked_ms at/after teardown. Direct-child exit alone is insufficient. A positive late accounting record may satisfy termination while deadline remains HOLD; a forced stop is never a successful fixture result.

Every check must PASS for the aggregate `PASS_SYNTHETIC`; otherwise `HOLD`. Each result separately returns binding, deadline, termination, integrity and fixture checks. Even the synthetic positive result always has `physical_boundary=HOLD_EXTERNAL_BOUNDARY`, `native_admission=NOT_AUTHORIZED`, `native_qualification=NOT_RUN`. Do not use this function to permit effects.

## Remaining NZ-008 integration

The contract does not authenticate a controller, verify signatures, establish trust in the expected metadata, reconstruct actual process membership, enforce or measure time, verify actual OS teardown or inspect log semantics. A hash binds bytes, not truth. The future external laboratory must independently establish authenticated provenance and freshness (including single-use run identity), verify fixture/command bytes, provide a protected evidence root and actual credential-free OS isolation, install an enforceable watchdog before launch and positively demonstrate complete tree reaping including blocked calls; obtain independent review and explicit authorization. An internally generated receipt cannot replace those obligations. The schema deliberately rejects non-synthetic mode; adopting an operational adapter or contract extension needs a separate mandate and qualification.

## Executed tests

Only the two new Python sources were staged into a fresh private cloud temporary directory. CPython 3.13.5, standard library only, scrubbed environment, isolated interpreter flags `-I -S -B`; discovery restricted to `test_external_boundary_contract.py`. Final execution: **29 methods PASS, 0 FAIL, 0 ERROR, 0 SKIP**, including missing required fields, identity mismatch, full-life chronology, timeout with positive reaping, late accounting, nonzero/absent accounting, manifest mutations and missing/failed fixture results. No process fixture, provider call, CI, Windows, simulator, M130, NEXUS or product app run.

Tested SHA-256:
- `tools/external_boundary_contract.py`: `94d84a456b50332a3ffe988600fbe92aea42abd9395c3ebd50213618a0eb893d`
- `tests/test_external_boundary_contract.py`: `7cd5f54552a79fd70410d880d240f10960966f241ad2c9e440832e785ee019dd`

NZ-019 reconciliation: the original test-source hash above contained a transcription error (63 characters). The original execution output and byte correlation were recovered; see [NZ-019 test evidence](nz019-test-evidence.md). This correction is documentary only. No new test execution was performed.

**WORKER DOT — candidate for independent review only.**
