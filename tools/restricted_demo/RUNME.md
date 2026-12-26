# NZ390 operator candidate | START HOLD

Restricted | Free-only | Learning OFF. NZ388 GO_STATIC_SCOPED applies only
to NZ384. It does not authorize this candidate or a live trial.

## Exact scope and changelog

Branch `candidate/nz390-restricted-launch-pin`. The external delivery SHA
pins this entire checkout including RUNME.md. Each row below is the sole
parent of the preceding revision, starting with NZ390.

| Revision | Commit | Tree |
|---|---|---|
| NZ384 | 7da67d66252c17509acacb5a0e39147e76673be6 | 6bc495e579950f7b0070d4d954867464ccd791a5 |
| NZ379 | 8911020d09c8ce28da1d573ea553e441590b11f8 | b47e52eab0c6af6e7de88e9a8cd12dd5bcdec7e6 |
| NZ374 | b262980681f5d67f8ffea4f148a3eb7b4b7ecd2a | 564a6870c26a384f892890244664be2692565d71 |
| NZ372 | 6d9c85985fecb4e1577dc1bed7298d94c29dc734 | 3b9224b4a6fb4c66bebb0b0865ba7b8a6f7dd9f0 |

| Change | Allowed path | Candidate Git blob |
|---|---|---|
| M | tools/restricted_demo/run_demo.py | 43136003d4112dd58787f0570d36329e46d7ec12 |
| M | tools/restricted_demo/test_run_demo.py | 4e001c79fd6e74df0e3e7f9b47b73d5b32fa1221 |
| M | tools/restricted_demo/RUNME.md | external readback |

Only the kit pin, lineage checks, matching fixture and instructions change.
NZ384 app.py remains `6489365e47114dcbbc462bbada963e1c7e569213`.
The NZ379 directory prefix is unchanged and grants no fallback.

The launcher verifies the branch, pin, parent, ancestry, exact change set,
clean index/worktree including ignored files and every tracked blob on disk.
Unchanged NZ374 primitives include `tools/restricted_demo/native.py`
(`b9cf1f627ef92345a0846db14c2f2aa0436698ba`) and `storage_paths.py`
(`817fd49ce18c8daa510b9b1d9505b9fb949af189`).

## Operator procedure in Windows CMD

Use the clean prepared checkout at `%USERPROFILE%\Desktop\NAZERA-NZ390`.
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
cd /d "%USERPROFILE%\Desktop\NAZERA-NZ390" && python -I -S -B tools\restricted_demo\run_demo.py --launch --commit PIN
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

26 December 2026, Windows CPython 3.13.3. Kit fixtures ran with
`python -I -S -B tools\restricted_demo\NAME.py` in separate processes.

| Fixture | Observed |
|---|---|
| test_run_demo | 9/9 including wrong pin, dirty status, inherited override and occupied port |
| test_launch | 3/3 with synthetic consent, failed recheck and locked fake handoff |
| tests/test_pair_console.py | 5/5 with isolated console definitions and fake I/O via unittest discovery |

The pin fixture rejects wrong ancestry, extra parents, wrong trees, scope
changes and ignored or untracked files. Require a native --check PASS on
the final published SHA and matching GitHub readback. Results for that SHA
must be recorded externally to avoid changing the pin.

No rehearsal, product startup, listener, live HTTP, browser, inference,
credential or existing application profile access, VM or elevation.
No full suite. Checks are point-in-time. Physical console input and the
original incident remain unverified.

Next step is independent SECURITY review of the pinned diff, consent, profile
lifetime and offline boundary. Require clearance and fresh operator approval
before any live validation. Acceptance then requires observed zero egress,
exclusive loopback only, pairing, local ISA, persisted authenticated STOP,
clean Ctrl+C exit, released port and preserved private profile.
