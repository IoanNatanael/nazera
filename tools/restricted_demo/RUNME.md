# NZ379 operator candidate · START HOLD

Restricted · Free-only · Learning OFF. No activation or authorization to start.
The operator reported a successful interactive acquisition-only rehearsal on
NZ374 at 23:08 EET on 26 December 2026 with CPython 3.13.3. NZ376's independent
GO covered only that rehearsal. Neither result qualifies NZ379 for launch.

## Exact scope and changelog

Branch `candidate/nz379-restricted-launch`, single parent
`b262980681f5d67f8ffea4f148a3eb7b4b7ecd2a` (NZ374 tree
`564a6870c26a384f892890244664be2692565d71`), itself on
`6d9c85985fecb4e1577dc1bed7298d94c29dc734`. The external delivery pin
identifies this report and the entire candidate. Verify the report's own
blob with `git rev-parse HEAD:tools/restricted_demo/RUNME.md` against delivery.

| Change | Allowed path | Candidate Git blob |
|---|---|---|
| M | app.py | a90815ca44aae23588479c130a992171491ee462 |
| M | restricted_policy.py | 8586975cae5e3cdeb564f5f2848d6a1853f592e2 |
| M | tools/restricted_demo/run_demo.py | f0ade6c5f2d0aa0dbe77ec2e24a1633bb7c3860b |
| M | tools/restricted_demo/test_boundary.py | 60c2822013a3aa309915a43af7fed07d8c17e049 |
| A | tools/restricted_demo/test_launch.py | 478723cedeb6b587019aa393802f7990a7b4b6c5 |
| M | tools/restricted_demo/RUNME.md | external readback |

The launcher verifies the branch, pin, parent, ancestry, exact change set,
clean index/worktree including ignored files and every tracked blob on disk.
Unchanged NZ374 primitives include `tools/restricted_demo/native.py`
(`b9cf1f627ef92345a0846db14c2f2aa0436698ba`) and `storage_paths.py`
(`817fd49ce18c8daa510b9b1d9505b9fb949af189`).

## Operator procedure in Windows CMD

Use the clean prepared checkout at `%USERPROFILE%\Desktop\NAZERA-NZ379`.
Substitute the independently verified 40-character delivery SHA for PIN.
Never derive trust from the local HEAD. Use Windows CPython 3.12–3.14
with no inherited RSA_DATA. From the checkout root choose exactly one mode.

* Default or `python -I -S -B tools\restricted_demo\run_demo.py --check --commit PIN`
  verifies prerequisites and snapshots port occupancy. No profile or app.
* `python -I -S -B tools\restricted_demo\run_demo.py --rehearse --commit PIN`
  acquires the session with CONFIRM OFFLINE and a fresh challenge, then exits
  before app import. Only verified empty directories are removed.
* **Pending SECURITY clearance of this exact pin and explicit operator approval.**
  Future single command from CMD, currently on hold

```bat
cd /d "%USERPROFILE%\Desktop\NAZERA-NZ379" && python -I -S -B tools\restricted_demo\run_demo.py --launch --commit PIN
```

Only after both approvals, verify the displayed SHA, fresh path, identities,
policy and endpoint. Type START OFFLINE followed by the displayed one-time
challenge. Never record the challenge, pairing code or token. Approval gates
are procedural. The CLI enforces interactive consent and cannot verify an
external SECURITY decision.

Launch repeats Git and native console checks after consent. Both directory
handles cover consent, ownership and DACL checks, session acquisition and
product usage in one process. Only SystemRoot and the exact new RSA_DATA
survive. Offline policy arms before application imports. The shared lifecycle
uses the existing exclusive IPv4 server on 127.0.0.1:8773. An occupied port
ends the attempt. Leave its owner alone. No automatic browser or discovery.

For a separately authorized live trial, manually visit the printed loopback
URL, type `pair` in the same console and redeem the code once. Verify local ISA
and authenticated STOP. STOP latches execution. Ctrl+C closes the server and
requests STOP reconciliation. A warning or nonzero exit requires investigation.
Locks remain until process exit even if daemon work outlives close. Preserve
the private session for local inspection of marker and ledger. No recursive
cleanup or reuse. Aborted attempts can leave directories if verification fails.

## Offline evidence and remaining gate

26 December 2026, Windows CPython 3.13.3. Standalone runs with
`python -I -S -B tools\restricted_demo\NAME.py` in separate processes.

| Fixture | Observed |
|---|---|
| test_run_demo | 9/9 including wrong pin, dirty status, inherited override and occupied port |
| test_native | 7/7 including owner, extra ACE, substitution, stale consent and guard races |
| test_launch | 3/3 including mode separation, redirected streams, rehearsal response denied, failed recheck, unknown content preserved and locked simulated handoff |
| test_boundary | 1/1 including synthetic authenticated STOP, persistence, Ctrl+C, close, recovery and console failure, restricted routes and monitored outbound denial |
| test_operator_pairing and test_stop_admission | 62/62 with temporary data and UTF-8 |
| node tools/restricted_demo/test_ui.js and node tests/test_operator_pairing_ui.js | both passed with mocked transport |

Real ephemeral IPv4 loopback bind only. Exclusive option 1, listening flag 0,
second bind rejected with Winsock 10048. Lifecycle used a fake server and
console. No product startup, product bind, live HTTP, browser, inference,
credential or legacy profile access, VM, paid call, CI, merge or activation.
No full suite. Checks are point-in-time and Python audit hooks are no OS
sandbox. No protection against a hostile same-user process is asserted.

Next step is independent SECURITY review of the pinned diff, consent, profile
lifetime and offline boundary. Require clearance and fresh operator approval
before any live validation. Acceptance then requires observed zero egress,
exclusive loopback only, pairing, local ISA, persisted authenticated STOP,
clean Ctrl+C exit, released port and preserved private profile.
