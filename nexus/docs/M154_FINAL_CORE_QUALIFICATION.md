# M154 — Final Core Integration & Qualification

Disposition: PARTIAL. The real M153 recovery interface is connected; complete-runtime execution has not occurred in this environment.

Authorized base 300f32d3b6c122fb8f55c847a86dd6ad2c8688ab, tree 01b93e401f9b458c6f260576a044fcd2b28e665a. Runnable code/fixture commit c0d807e3bdb8672a94b26d0f4bd315e5030da7a6, tree 2968222564b073a11a02732dcef247c226aaf422. This documentation follow-up does not alter those runtime/test blobs.

## Focused integration correction

- The core previously attempted to discover a nonexistent `lookup_saved_attempt` export. Now it calls the actual M153 `nexus_opencode_host.recover_host(job,cancel)` with the original persisted job, without renewing its deadline or invoking `run_host`. It accepts a typed, non-fallback terminal host result only with `evidence.recovery == VERIFIED`; unknown results stay UNCERTAIN. Existing partial evidence is not replaced by a bare missing/untrusted-journal diagnostic. Recheck mission/attempt/executor, mandate hash and persisted job/result binding after read-only I/O.
- Existing result reporting, retirement and STOP/PAUSE fences remain in place. No new runtime path, supervisor, registry, provider, or installation.
- M152 fixture patches the real exported API (no create=True alias), exercises actual typed unknown/verified results and rejects a success without verification. Distinct test Coordinator turns now carry distinct turn IDs. Older fallback regression used a superseded text adapter and a boolean dispatch return; its mocks now use the actual typed host boundary. Assertions check execution mode, exact replacement attempt, no fallback after possible effects, and no reinterpretation of engineering without a source contract.
- Three M154 full-store/controller/host tests use real local Git, actual host journal seals/readback and actual test subprocesses, with only model/namespace behavior simulated by the existing M151 fixture. They cover restart after host finish but before core result persistence (including expired authority and host STOP), corrupted final evidence with independent mission eligibility, and the exact M153 sample.py task routed through the controller during Codex cooldown and then reporting. Fixture claims are planned assertions, not observed PASS results.

## Single qualification command

From an existing authenticated NAZERA checkout, fetch only the candidate and create a disposable detached checkout at the pinned runnable commit. No merge, installation, release or change to the live checkout:

    git fetch origin candidate/f12-rc3-m154-final-core-qualification
    git worktree add --detach ../nazera-m154-qualification c0d807e3bdb8672a94b26d0f4bd315e5030da7a6
    cd ../nazera-m154-qualification

Run **one command** from that checkout on Linux/WSL, with an existing Python environment (>=3.12; Python 3.13 recommended), Node with node:test, Git, unshare, ip, preinstalled PySide6 and psutil:

    python -B nexus/qualify_rc3.py --expect c0d807e3bdb8672a94b26d0f4bd315e5030da7a6

The runner verifies HEAD and records its tree, archives only tracked files at that exact commit to a disposable directory, creates isolated home/temp directories with a restricted environment, restricts Git protocol to local file, and runs tests in a separate user/network/PID namespace. Only loopback is enabled; no external provider or GitHub communication is allowed during qualification. Use a host where unprivileged user/network namespaces are permitted. If unavailable, the runner fails rather than falling back to an unrestricted test run.

27 explicit Python suites and 10 Node suites cover the full actual orchestrator/store/controller, host local-engineering integration, authority, recovery, quiet, independent progression, reporting, maintenance, browser fixtures, rotation and relevant regressions. All 37 declared suite paths exist in the exact pinned tree. The older M150 method fixture is only a regression within this full run, not a substitute for it. Each suite is a bounded subprocess group, default 240 seconds, with a retained verbose log; summary.json records the exact commit/tree, environment, commands, observed counts, exit codes, durations and suite status. Nonzero exit for any failure, timeout, skipped/expected-failure tests, missing required suite or failed prerequisite. No credentials or packages are installed. Supply --output NEW_DIRECTORY for a chosen retained evidence location. The output is a local qualification record, not a release approval.

## Actual execution evidence in the present environment

- Python 3.13.5, Node v22.16.0, Git 2.47.3.
- `git -C /mnt/data rev-parse --show-toplevel`: exit 128, not a Git repository. Filesystem inspection found prior /tmp/m148 and /tmp/m150 extracts only, not a complete checkout. No repeated DNS or archive materialization attempts.
- `unshare --user --map-root-user --net --pid --fork --kill-child /bin/true`: exit 0.
- `unshare --user --map-root-user --net --pid --fork --kill-child sh -c 'ip link set lo up && ip -j link show'`: exit 0; exactly interface lo, UP. This verifies the isolation prerequisite only, not any NEXUS code.
- importlib.util.find_spec: psutil present; PySide6 missing. No installation authorized.
- GitHub readback of all changed code/fixture blobs, exact base comparison and 37 required suite paths verified. Full runner and all NEXUS integration suites NOT_RUN. No previous fixture passes counted as M154 tests. No actual provider calls, CI dispatch, merge or release.

Remaining blocker: execute the single command on the exact full checkout in a suitable existing environment, collect actual failures (if any), and review full logs and summary before acceptance. Native host recovery is covered by the new runnable fixture; Windows/WSL real transport, live provider and Brave production operation are not established by this offline qualification. M155 host/bootstrap/policy scope unchanged. No RC3 acceptance declared.
